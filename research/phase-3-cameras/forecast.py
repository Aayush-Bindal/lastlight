"""Reconstruct archived forecasts without reading study photographs or labels."""

import json
import sys
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256

import pandas as pd
from cameras import OUT, PROJECT, SITES, events, save
from sky import sample_points

sys.path.insert(0, str(PROJECT / "research/phase-1-weather"))
from features import dataset, geometry, gfs
from train import fit, select

CUTOFF = "2016-05-01"
LEADS = (360, 180, 45)


def track(point, target, bearing, rotation):
    # Keep true solar azimuth in the model for both directions.
    points = sample_points(*point, (bearing + rotation) % 360, wide=True)
    return gfs(None, target, points, bearing)


def matched_training():
    source = dataset("gfs")
    source = source[source.day < CUTOFF]
    control = []
    for idx, row in source.sort_values("day").iterrows():
        target, bearing, points = geometry(row.city, date.fromisoformat(row.day))
        try:
            x = track(points[0], target, bearing, 180)
        except ValueError as exc:
            if str(exc) != "outside forecast grid":
                raise
            continue
        control.append(
            dict(
                idx=idx,
                city=row.city,
                day=row.day,
                good=row.good,
                residual=row.residual,
                **x,
            )
        )
    opposite = pd.DataFrame(control).set_index("idx").sort_index()
    original = source.loc[opposite.index]
    if not original[["city", "day", "good", "residual", "total", "bearing"]].equals(
        opposite[["city", "day", "good", "residual", "total", "bearing"]]
    ):
        raise ValueError("Unmatched baseline inputs")
    return original, opposite, len(source) - len(original)


def issue(day, target):
    run = datetime.combine(day, time(12), UTC)
    if any(target - timedelta(minutes=m) < run + timedelta(hours=8) for m in LEADS):
        raise ValueError("Forecast unavailable at one or more leads")
    return run


def freeze():
    original, opposite, excluded = matched_training()
    sun = fit(original)
    reverse = fit(opposite)
    records = []
    for site, day, target, bearing in events():
        run = issue(day, target)
        x = track(SITES[site], target, bearing, 0)
        y = track(SITES[site], target, bearing, 180)
        a, b = pd.DataFrame([x]), pd.DataFrame([y])
        records.append(
            {
                "site": site,
                "day": str(day),
                "sunset": target.isoformat(),
                "position": SITES[site],
                "cycle": run.isoformat(),
                "lead_hours": 12 if target < run + timedelta(hours=12) else 18,
                "decisions": {
                    str(m): (target - timedelta(minutes=m)).isoformat() for m in LEADS
                },
                "sunward": x,
                "opposite": y,
                "local": float(sun["point"].predict_proba(select(a, "point"))[0, 1]),
                "toward": float(sun["boost"].predict_proba(a)[0, 1]),
                "away": float(reverse["boost"].predict_proba(b)[0, 1]),
                "rank": float(sun["rank"].predict(a)[0]),
            }
        )
    payload = {
        "through": original.day.max(),
        "training_rows": len(original),
        "excluded": excluded,
        "records": records,
    }
    raw = json.dumps(payload, indent=2, allow_nan=False).encode()
    OUT.mkdir(exist_ok=True, parents=True)
    dest = OUT / "forecast.json"
    if dest.exists() and dest.read_bytes() != raw:
        raise ValueError("Changed forecast. Use a new study folder.")
    save(dest, raw)
    print(
        len(original),
        "matched rows,",
        excluded,
        "outside grid,",
        len(records),
        "forecasts",
        sha256(raw).hexdigest(),
    )


if __name__ == "__main__":
    freeze()
