"""Generate independent satellite-only predictions without reading any outcomes."""

import json
from datetime import timedelta
from hashlib import sha256

import numpy as np

from .archive import ROOT, collect, stamps
from .common import OUT, SITES, days, decision, event, save
from .satellite import grid, motion, sample

OFFSETS = np.arange(-20, 31, 5)
METHODS = ("local", "static", "motion", "opposite")
RADIUS = 6371.0
# Points across and along the solar bearing, plus rays extending towards the sun.
ALONG, SIDE = np.meshgrid(np.arange(8, 65, 8), np.arange(-24, 25, 8))
DIST = np.arange(10, 321, 10)
WEIGHTS = np.exp(-np.hypot(ALONG, SIDE) / 60)


def ray_height(top, elevation):
    return (
        top[..., None]
        + DIST * np.tan(elevation)
        + DIST * (ALONG[..., None] + 0.5 * DIST) / RADIUS
    )


def illumination(grid, az, elevation, shift):
    dx, dy = shift
    sx, sy = np.sin(az), np.cos(az)
    x = ALONG * sx + SIDE * sy - dx
    y = ALONG * sy - SIDE * sx - dy
    cloud, top = sample(grid, x, y)
    known = np.isfinite(cloud)
    if known.mean() < 0.65:
        return np.nan
    # A missing height on a cloudy pixel is uncertain. Try a 4 km layer and
    # retain a separate count of missing retrievals in the output.
    height = np.where(np.isfinite(top), top, 4.0)
    mask, block = sample(grid, x[..., None] + DIST * sx, y[..., None] + DIST * sy)
    ray = ray_height(height, elevation)
    earth = np.any(ray <= 0, axis=-1)
    valid = np.isfinite(mask)
    obstruction = np.where(valid, np.where(np.isfinite(block), block, 4.0) >= ray, 0.5)
    # Proxy for extinction. A height retrieval cannot resolve thickness or multilayer clouds.
    transmission = np.exp(-0.36 * np.sum(obstruction, axis=-1))
    apparent = height - np.hypot(ALONG, SIDE) ** 2 / (2 * RADIUS)
    visible = np.clip(apparent / 2, 0, 1)
    usable = known & (valid.mean(axis=-1) >= 0.6)
    if usable.mean() < 0.55:
        return np.nan
    effect = visible * transmission * cloud * (~earth)
    return float(np.average(effect[usable], weights=WEIGHTS[usable]))


def trajectory(last, lat, bearing, age, velocity):
    radians = np.radians(bearing)
    values = []
    for minute in OFFSETS:
        # Linearised solar elevation near sunset. Assume a level sea horizon.
        # Keep the same descending sun in the opposite-bearing control.
        elevation = np.radians(
            -0.833 - 0.25 * minute * np.cos(np.radians(lat)) * abs(np.sin(radians))
        )
        shift = (age + minute) / 10 * np.asarray(velocity)
        # Downweight bright daylight when little reddening is expected.
        redness = np.clip((np.radians(4) - elevation) / np.radians(4), 0, 1)
        values.append(redness * illumination(last, radians, elevation, shift))
    return np.asarray(values)


def peak(curve):
    if not np.all(np.isfinite(curve)):
        return None
    # Return all peak times as unknown for a flat response.
    best = np.flatnonzero(curve == curve.max())
    return dict(
        score=float(np.mean(np.sort(curve)[-3:])),
        peak=int(OFFSETS[best[0]]) if len(best) == 1 else None,
    )


def predict(grids, lat, bearing, age):
    last = grids[-1]
    translation = motion(grids)
    if translation is None:
        return None
    x, y, error = translation

    # Vary extrapolated displacement to avoid depending on a single motion estimate.
    def moving(az):
        return np.mean(
            [
                trajectory(last, lat, az, age, np.array([x, y]) * m)
                for m in (0.75, 1, 1.25)
            ],
            axis=0,
        )

    a = trajectory(last, lat, bearing, age, (0, 0))
    b = moving(bearing)
    c = moving((bearing + 180) % 360)
    crop = last[:, 96:105, 96:105]
    if np.isfinite(crop[0]).mean() < 0.65:
        return None
    frac = float(np.nanmean(crop[0]))
    preds = dict(
        local=dict(score=4 * frac * (1 - frac), peak=None),
        static=peak(a),
        motion=peak(b),
        opposite=peak(c),
    )
    return dict(
        predictions=preds,
        km_per_10min=[x, y],
        match_error=error,
        cloud_fraction=frac,
        missing_height_fraction=float(np.mean((crop[0] == 1) & ~np.isfinite(crop[1]))),
    )


def run():
    path = OUT / "manifest.json"
    raw = path.read_bytes()
    manifest = json.loads(raw)
    if [r["day"] for r in manifest] != [str(day) for day in days()]:
        raise ValueError("Wrong trial dates")
    output = []
    for day, record in zip(days(), manifest):
        cutoff = decision(day)
        if record != collect(day, False):
            raise ValueError("Archive or availability changed")
        scans = record["scans"]
        for site, loc in SITES.items():
            time, bearing = event(site, day)
            row = dict(
                site=site,
                day=str(day),
                sunset=time.isoformat(),
                decision=cutoff.isoformat(),
                estimate=None,
            )
            if scans:
                grids = [grid([ROOT / k for k in keys], loc) for keys in scans]
                age = (time - stamps(scans[-1][0])[1]) / timedelta(minutes=1)
                row["estimate"] = predict(grids, loc[0], bearing, age)
            output.append(row)
    target = OUT / "predictions.json"
    save(target, dict(manifest_sha256=sha256(raw).hexdigest(), events=output))
    digest = sha256(target.read_bytes()).hexdigest()
    print(
        len(output),
        "scheduled,",
        sum(bool(r["estimate"]) for r in output),
        "retrieved",
        digest,
    )


if __name__ == "__main__":
    run()
