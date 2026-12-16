"""Input extraction only. No prior scores are used."""

import csv
import gzip
import json
import sys
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.io import netcdf_file

from archive import FIELDS, OUT, ROOT

sys.path.insert(0, str(ROOT.parent))
from research.benchmarks.stanford_data import (
    batches,
    cache_path,
    geometry,
    grid,
    labels,
    validate,
)

LAYERS = ["total", "low", "mid", "high"]


def features(values, bearing):
    # Local point, then three tracks, each at 25/75/150/250/350 km.
    x = np.array(values, float)
    if x.shape != (16, 4) or not np.all((0 <= x) & (x <= 100 + 1e-10)):
        raise ValueError(f"invalid cloud field {x.shape} {x.min()} {x.max()}")
    x = x.clip(0, 100)
    result = dict(zip(LAYERS, x[0]))
    corridor = x[1:].reshape(3, 5, 4)
    for name, segment in [("near", corridor[:, :2]), ("far", corridor[:, 2:])]:
        for key, v in zip(LAYERS, segment.mean(axis=(0, 1))):
            result[f"{name}_{key}"] = v
    result.update(
        bearing=bearing,
        patchiness=corridor[:, :, 0].std(),
        low_barrier=corridor[:, :, 1].max(axis=1).min(),
        contrast=x[0, 3] - corridor[:, :, 1].mean(),
    )
    return result


def era(events):
    from weather import at

    table = {}
    for batch in batches(events):
        with gzip.open(cache_path(*batch), "rt") as f:
            data = json.load(f)
        city, start, end, points = batch
        validate(data, start, end, points)
        for pt, part in zip(points, data):
            for i in range((end - start).days + 1):
                table[city, pt, start + timedelta(days=i)] = (part["hourly"], i * 24)

    def extract(city, target, points, bearing):
        t = target.timestamp()

        def sample(pt, field):
            parts = []
            for h in (int(t // 3600), int(t // 3600) + 1):
                stamp = datetime.fromtimestamp(h * 3600, UTC)
                a, offset = table[city, grid(pt), stamp.date()]
                index = offset + stamp.hour
                if a["time"][index] != h * 3600:
                    raise ValueError("Wrong ERA5 sample time")
                parts.append(a[field][index])
            return at(
                {
                    "time": [int(t // 3600) * 3600, int(t // 3600) * 3600 + 3600],
                    field: parts,
                },
                field,
                int(t),
                100,
                field == "precipitation",
            )

        names = ["cloud_cover" + s for s in ("", "_low", "_mid", "_high")]
        out = features([[sample(p, n) for n in names] for p in points], bearing)
        return dict(
            out,
            humidity=sample(points[0], "relative_humidity_2m"),
            rain=sample(points[0], "precipitation"),
        )

    return extract


@lru_cache(maxsize=4)
def read_run(day, lead):
    with netcdf_file(OUT / f"{day}-{lead}.nc", mmap=False) as f:
        v = f.variables
        bounds = next(
            a for k, a in v.items() if k.endswith("_bounds") and k.startswith("time")
        )
        if (
            bounds.units.decode() != f"Hour since {day}T12:00:00Z"
            or list(bounds.data.ravel()) != [lead - 6, lead]
            or float(v["reftime"].data) != 0
            or any(v[k].units != b"%" for k in FIELDS)
        ):
            raise ValueError("Unexpected run or units")
        lat, lon = v["latitude"][:], v["longitude"][:] - 360
        data = np.stack([v[k][0] for k in FIELDS], axis=-1)
        if (
            data.shape != (113, 241, 4)
            or not np.array_equal(np.sort(lat), np.arange(22, 50.25, 0.25))
            or not np.array_equal(np.sort(lon), np.arange(-129, -68.75, 0.25))
            or not np.all((data >= 0) & (data <= 100))
        ):
            raise ValueError(f"Invalid GFS grid for {day}-{lead}")
        return lat, lon, data


def gfs(city, target, points, bearing):
    return features(gfs_cells(target, points), bearing)


def gfs_cells(target, points):
    """Return raw layer percentages in the requested spatial order."""
    run = datetime.combine(target.date(), datetime.min.time(), UTC).replace(hour=12)
    if target - timedelta(minutes=45) < run + timedelta(hours=8):
        raise ValueError("insufficient publication buffer")
    lead = 12 if target < run + timedelta(hours=12) else 18
    if not run + timedelta(hours=lead - 6) <= target < run + timedelta(hours=lead):
        raise ValueError("sunset outside interval")
    return grid_cells(target.date(), lead, points)


def grid_cells(day, lead, points):
    lat, lon, data = read_run(day, lead)

    def pick(p):
        i, j = np.abs(lat - p[0]).argmin(), np.abs(lon - p[1]).argmin()
        if max(abs(lat[i] - p[0]), abs(lon[j] - p[1])) > 0.126:
            raise ValueError("outside forecast grid")
        return data[i, j]

    return [pick(p) for p in points]


def dataset(source):
    events = labels()
    with (ROOT / "stanford/sunset_quality_scores.csv").open() as f:
        strength = {
            (r["City"], date.fromisoformat(r["Date"])): float(
                r["Residual After Controlling for Time"]
            )
            for r in csv.DictReader(f)
        }
    extract = era(events) if source == "era" else gfs
    rows = []
    for (city, day), y in sorted(events.items(), key=lambda item: item[0][1]):
        target, bearing, points = geometry(city, day)
        x = extract(city, target, points, bearing)
        rows.append(
            dict(city=city, day=str(day), good=y, residual=strength[city, day], **x)
        )
    return pd.DataFrame(rows).sort_values(["city", "day"]).reset_index(drop=True)
