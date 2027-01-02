"""Fit on three earlier cameras. Freeze all later predictions before joining outcomes."""

import argparse
from hashlib import sha256

import numpy as np
import pandas as pd

from research.burnaby import DAYS
from research.burnaby.weather_scores import inputs
from research.sky_study.common import save
from research.v0_7 import transfer
from research.v0_7.fetch import CUTOFF, SEASON
from research.v0_7.fields import grid, hours_since_run, nearest, windows
from research.v0_7.outcomes import LOCATIONS, TRAIN, VIEWS, center
from sunset_model.sky import sample_points

from . import OUT
from .model import features, fit, predict

ANGLES = tuple(range(0, 360, 45))
LOCK = OUT / "frozen.json"


def train():
    rows, clouds = [], []
    for day in SEASON:
        if day >= CUTOFF:
            continue
        for site in TRAIN:
            shift, peak = transfer.observed(VIEWS[site], center(site, day))
            if shift is None or peak is None:
                continue
            a, b, hours = windows(LOCATIONS[site], day)
            clouds.append(a if hours < 12 else b)
            rows.append({"site": site, "day": str(day), "shift": shift, "peak": peak})
    labels = pd.DataFrame(rows)
    if set(labels.site) != set(TRAIN) or set(TRAIN) & set(transfer.SITES):
        raise ValueError("Site overlap or missing training site")
    return {
        "training": labels.site.value_counts().to_dict(),
        "model": fit(features(clouds), labels),
        "local": fit(features(clouds, local=True), labels),
    }


def rotated(site, day):
    coords = LOCATIONS[site]
    hours, bearing = hours_since_run(coords, day)
    if hours < 8.75 or hours >= 18:
        raise ValueError("Unexpected forecast horizon")
    lat, lon, cloud = grid(day, 12 if hours < 12 else 18)
    result = {}
    for angle in ANGLES:
        points = np.asarray(sample_points(*coords, bearing + angle, wide=True))
        try:
            result[angle] = cloud[
                nearest(lat, points[:, 0]), nearest(lon, points[:, 1])
            ]
        except ValueError:
            if angle == 0:
                raise
            # Do not clip a rotated track at the archive boundary.
    return result


def freeze():
    bundle = train()
    print("Training", bundle["training"], flush=True)
    keys = transfer.KEYS
    tracks = [rotated(site, day) for site, day in keys]
    west = pd.DataFrame([(s, str(d)) for s, d in keys], columns=["site", "day"])
    west["local08"] = predict(bundle["local"], [v[0] for v in tracks], local=True)
    for angle in ANGLES:
        indices = [i for i, v in enumerate(tracks) if angle in v]
        if indices:
            west.loc[indices, "v08" if angle == 0 else f"rot{angle}"] = predict(
                bundle["model"], [tracks[i][angle] for i in indices]
            )
    print("Western forecasts", len(west), flush=True)
    # Same frozen candidate, using instantaneous and six-hour GFS respectively.
    records = [inputs(d) for d in DAYS]
    snap = [r[-1] for r in records]
    means = [r[2] if r[4] < 12 else r[3] for r in records]
    burnaby = pd.DataFrame(
        {
            "day": list(map(str, DAYS)),
            "v08": 100 * predict(bundle["model"], snap),
            "v08_mean": 100 * predict(bundle["model"], means),
            "local08": 100 * predict(bundle["local"], snap, local=True),
        }
    )
    save(
        LOCK,
        {
            **bundle,
            "west": west.astype(object).where(west.notna(), None).to_dict("records"),
            "burnaby": burnaby.to_dict("records"),
        },
    )
    print("Frozen", sha256(LOCK.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit", action="store_true", required=True)
    parser.parse_args()
    freeze()
