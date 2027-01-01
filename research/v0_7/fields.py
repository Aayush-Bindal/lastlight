"""Archived Canadian forecasts. These functions never read targets."""

from datetime import UTC, datetime, time
from functools import lru_cache

import numpy as np
from scipy.io import netcdf_file

from sunset_model.sky import sample_points, sunset

from .fetch import FIELDS, WEST, path


@lru_cache(maxsize=24)
def grid(day, lead, region=WEST):
    if lead not in (12, 18):
        raise ValueError("Unexpected lead")
    north, south, west, east = region
    expected_lat = np.arange(north, south - 0.01, -0.25)
    expected_lon = np.arange(west, east + 0.01, 0.25)
    with netcdf_file(path(day, lead, region), "r", mmap=False) as ds:
        v = ds.variables
        clock = f"Hour since {day}T12:00:00Z".encode()
        if v["reftime"].units != clock or v["reftime"].data.item() != 0:
            raise ValueError("Unexpected initialization")
        layers = []
        for field in FIELDS:
            x = v[field]
            dim = x.dimensions[0]
            bounds = v[dim + "_bounds"]
            if (
                x.dimensions[1:] != ("latitude", "longitude")
                or x.shape != (1, len(expected_lat), len(expected_lon))
                or x.units != b"%"
                or bounds.units != clock
                or not np.array_equal(bounds[:], [[lead - 6, lead]])
            ):
                raise ValueError("Wrong forecast field or validity")
            layers.append(x[0].astype(float) / 100)
        lat = v["latitude"][:].astype(float)
        lon = v["longitude"][:].astype(float) - 360
        if not (
            np.array_equal(lat, expected_lat) and np.array_equal(lon, expected_lon)
        ):
            raise ValueError("Unexpected grid")
        a = np.stack(layers, axis=-1)
        if not np.all((0 <= a) & (a <= 1)):
            raise ValueError("Missing or invalid cloud layer")
        return lat, lon, a


def nearest(axis, values):
    distances = np.abs(axis[None, :] - values[:, None])
    if not (distances.min(axis=1) <= 0.125001).all():
        raise ValueError("Track extends beyond the grid")
    return distances.argmin(axis=1)


def hours_since_run(coords, day):
    when, bearing = sunset(day, *coords)
    hours = (
        when.astimezone(UTC) - datetime.combine(day, time(12), UTC)
    ).total_seconds() / 3600
    return hours, bearing


def windows(coords, day, opposite=False, region=WEST):
    hours, bearing = hours_since_run(coords, day)
    if not 8.75 <= hours < 18:
        raise ValueError("Invalid lead or inadequate publication buffer")
    points = np.asarray(
        sample_points(*coords, (bearing + 180 * opposite) % 360, wide=True)
    )
    blocks = []
    for lead in (12, 18):
        lat, lon, cells = grid(day, lead, region)
        blocks.append(cells[nearest(lat, points[:, 0]), nearest(lon, points[:, 1])])
    return *blocks, hours
