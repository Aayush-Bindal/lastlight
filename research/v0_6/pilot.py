"""Retrospective external comparison with fixed camera sequences. No human labels."""

import json
import sys
from datetime import UTC, datetime, time

import numpy as np
import pandas as pd
from archive_rows import OUT, PHASE_ONE, ROOT, load
from features import gfs_cells, grid_cells
from model import features, fit, predict
from sky import sample_points
from temporal import temporal_features, windows

sys.path.insert(0, str(PHASE_ONE.parent / "phase-3-cameras"))
from cameras import SITES, events
from forecast import CUTOFF, matched_training
from pair import agreement


def predictions():
    rows, cubes = load()
    matched, _, _ = matched_training()
    subset = rows.loc[matched.index]
    if (
        not subset[["city", "day"]].equals(matched[["city", "day"]])
        or subset.day.max() >= CUTOFF
    ):
        raise ValueError("Mismatched camera training cohort")
    trained = fit(features(cubes[subset.index]), subset)
    temporal = fit(windows(subset.reset_index(drop=True), cubes[subset.index]), subset)
    keys, fields, early, late, hours = [], [], [], [], []
    for site, day, when, bearing in events():
        points = sample_points(*SITES[site], bearing, wide=True)
        fields.append(np.asarray(gfs_cells(when, points))[:, 1:] / 100)
        for h, group in [(12, early), (18, late)]:
            group.append(np.asarray(grid_cells(day, h, points))[:, 1:] / 100)
        hours.append(
            (when - datetime.combine(day, time(12), UTC)).total_seconds() / 3600
        )
        keys.append((site, str(day)))
    frame = pd.DataFrame(keys, columns=["site", "day"]).join(
        predict(trained, features(fields))
    )
    frame["temporal"] = predict(
        temporal, temporal_features(np.array(early), np.array(late), np.array(hours))
    ).saanjh
    frame.to_csv(OUT / "camera-weather.csv", index=False)
    return frame


if __name__ == "__main__":
    weather = predictions()
    images = pd.read_csv(ROOT / "camera-study" / "pairs.csv")
    rows = images.merge(weather, on=["site", "day"], validate="one_to_one", how="left")
    if len(rows) != 57 or rows.saanjh.isna().any():
        raise ValueError("Expected all 57 paired evenings")
    results = {
        site: agreement(
            group, "median", ["local", "toward", "away", "rank", "saanjh", "temporal"]
        )
        for site, group in rows.groupby("site")
    }
    print(results)
    (OUT / "camera-agreement.json").write_text(
        json.dumps(results, indent=2, allow_nan=False)
    )
