"""Decode paired ABI masks and heights on an observer-centred grid, km."""

from functools import lru_cache

import h5py
import numpy as np
from pyproj import Geod
from scipy.ndimage import map_coordinates

STEP = 4
CENTER = 100
AXIS = (np.arange(2 * CENTER + 1) - CENTER) * STEP
X, Y = np.meshgrid(AXIS, AXIS)


@lru_cache
def coordinates(lat, lon):
    azimuth = np.degrees(np.arctan2(X, Y))
    return Geod(ellps="WGS84").fwd(
        np.full_like(X, float(lon), dtype=float),
        np.full_like(X, float(lat), dtype=float),
        azimuth,
        1000.0 * np.hypot(X, Y),
    )[:2]


def scan_angles(lon, lat, height, attrs):
    # Project a point on an elevated ellipsoid along the GOES x-sweep sightline.
    a = attrs["semi_major_axis"].item()
    b = attrs["semi_minor_axis"].item()
    if attrs["sweep_angle_axis"] != b"x":
        raise ValueError("Only ABI x sweep supported")
    phi = np.radians(lat)
    lam = np.radians(lon - attrs["longitude_of_projection_origin"].item())
    n = a / np.sqrt(1 - (1 - (b / a) ** 2) * np.sin(phi) ** 2)
    r = (n + height) * np.cos(phi)
    dx = a + attrs["perspective_point_height"].item() - r * np.cos(lam)
    east = r * np.sin(lam)
    north = (n * (b / a) ** 2 + height) * np.sin(phi)
    return np.arctan2(east, np.hypot(dx, north)), np.arctan2(north, dx)


def pixel(axis, angle):
    attrs = axis.attrs
    return np.rint(
        (angle - attrs["add_offset"].item()) / attrs["scale_factor"].item() - axis[0]
    ).astype(int)


def lookup(f, field, angles):
    x, y = angles
    j, i = pixel(f["x"], x), pixel(f["y"], y)
    v = f[field]
    ok = (i >= 0) & (j >= 0) & (i < v.shape[0]) & (j < v.shape[1])
    if not ok.any():
        raise ValueError("Outside scan")
    # Read just the local rectangle. Invalid pixels never mean clear sky.
    ii, jj = i[ok], j[ok]
    l, t = jj.min(), ii.min()

    def read(ds):
        return ds[t : ii.max() + 1, l : jj.max() + 1][ii - t, jj - l]

    data = read(v)
    good = (read(f["DQF"]) == 0) & (data != v.attrs["_FillValue"].item())
    if field == "HT":
        good &= data <= v.attrs["valid_range"][1]
        data = (
            data * v.attrs["scale_factor"].item() + v.attrs["add_offset"].item()
        ) / 1000
    else:
        good &= data <= 1
    out = np.full(i.shape, np.nan)
    out[ok] = np.where(good, data, np.nan)
    return out


def grid(pair, site):
    lon, lat = coordinates(*site)
    with h5py.File(pair[0]) as hf, h5py.File(pair[1]) as mf:
        proj = hf["goes_imager_projection"].attrs
        for name in (
            "longitude_of_projection_origin",
            "perspective_point_height",
            "sweep_angle_axis",
        ):
            if proj[name] != mf["goes_imager_projection"].attrs[name]:
                raise ValueError("Mismatched projections")
        angles = scan_angles(lon, lat, 0, proj)
        ht = lookup(hf, "HT", angles)
        # One inverse-parallax iteration using the nearest coarse cloud-top retrieval.
        angles = scan_angles(lon, lat, 1000 * np.nan_to_num(ht), proj)
        bcm = lookup(mf, "BCM", angles)
        top = lookup(hf, "HT", angles)
        return np.stack([bcm, np.where(bcm == 0, 0, np.where(bcm == 1, top, np.nan))])


def motion(grids):
    """Estimate translation per 10 min from two consecutive transitions."""
    # Compare identical central areas, retaining a no-motion tie breaker.
    radius = 20

    def crop(m, x=0, y=0):
        return m[
            :,
            CENTER - radius + y : CENTER + radius + y,
            CENTER - radius + x : CENTER + radius + x,
        ]

    candidates = []
    for x in range(-5, 6):
        for y in range(-5, 6):
            errors = []
            for a, b in zip(grids, grids[1:]):
                before, after = crop(a), crop(b, x, y)
                diff = np.abs(before - after)
                if np.isfinite(diff[0]).mean() < 0.6:
                    break
                err = np.nanmean(diff[0])
                if np.isfinite(diff[1]).mean() > 0.3:
                    err += np.nanmean(diff[1]) / 12
                errors.append(err)
            if len(errors) == 2:
                candidates.append((np.mean(errors) + 0.004 * np.hypot(x, y), x, y))
    if not candidates:
        return None
    err, x, y = min(candidates)
    return x * STEP, y * STEP, float(err)


def sample(grid, x, y):
    return np.stack(
        [
            map_coordinates(
                field,
                [CENTER + y / STEP, CENTER + x / STEP],
                order=0,
                mode="constant",
                cval=np.nan,
            )
            for field in grid
        ]
    )
