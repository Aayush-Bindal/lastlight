"""Run a saved Saanjh weather snapshot locally. No fetching or uploading."""

import argparse
import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
from archive_rows import OUT
from model import VERSION, features, field, predict
from sky import sample_points, sunset


def snapshot(payload, day=None):
    data = payload.get("data", payload)
    if day and payload.get("day", day) != day:
        raise ValueError("Date disagrees with the snapshot")
    day = day or payload.get("day")
    if not day:
        raise ValueError("Supply --day YYYY-MM-DD for snapshots without a date")
    try:
        points = np.asarray(data["points"], dtype=float)
        cube = field(data["models"]["gfs_global"])
    except (KeyError, TypeError) as exc:
        raise ValueError(
            "A full GFS snapshot with point coordinates is required"
        ) from exc
    if points.shape != (16, 2) or not np.isfinite(points).all():
        raise ValueError("Missing or invalid sample points")
    lat, lon = points[0]
    _, bearing = sunset(date.fromisoformat(day), lat, lon)
    expected = sample_points(lat, lon, bearing, wide=True)
    if not np.allclose(points, expected, atol=0.001, rtol=0):
        raise ValueError("Location order or sunset direction disagrees with the date")
    return day, data, cube


def score_snapshot(bundle, payload, day=None):
    day, data, cube = snapshot(payload, day)
    row = predict(bundle, features(cube[None])).iloc[0]
    warnings = list(data.get("warnings", []))
    warnings.append(
        "US six-hour forecast training. Transfer to hourly GFS is unverified."
    )
    if day <= bundle["through"]:
        warnings.append("Date overlaps the training period. Exclude from validation.")
    return {
        "model": VERSION,
        "day": day,
        "source": "gfs_global",
        "cycle_utc": data.get("run_utc"),
        "index": round(float(row.saanjh) * 100, 1),
        "activity_signal": round(float(row.event), 4),
        "relative_position": round(float(row.order), 4),
        "interpretation": "Research index for sunset posting activity. Sky beauty is unverified.",
        "warnings": warnings,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--day")
    args = parser.parse_args()
    payload = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
    print(
        json.dumps(
            score_snapshot(joblib.load(OUT / "weather.joblib"), payload, args.day),
            indent=2,
            allow_nan=False,
        )
    )
