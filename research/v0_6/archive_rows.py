"""Build matched local inputs for Saanjh 0.6 and an isolated 0.5 comparison."""

import csv
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

PHASE_ONE = Path(__file__).resolve().parents[1] / "phase-1-weather"
sys.path.insert(0, str(PHASE_ONE))

from features import ROOT, geometry, gfs_cells, labels
from twilight import frame

OUT = ROOT / "saanjh-0.6"


def baseline(cells):
    # Same 16 locations and sunset instant as the new model. No rain, RH,
    # aerosol or vertical profile data in this archive. Use dry neutral inputs.
    points = [
        {"low": low, "mid": mid, "high": high, "rain": 0.0, "rh": 50.0}
        for low, mid, high in cells
    ]
    return frame(points, -0.833, None, wide=True, colour=True)["score"]


def collect():
    events = labels()
    with (ROOT / "stanford/sunset_quality_scores.csv").open() as stream:
        target = {
            (r["City"], date.fromisoformat(r["Date"])): float(
                r["Residual After Controlling for Time"]
            )
            for r in csv.DictReader(stream)
        }
    records, cubes = [], []
    for city, day in sorted(events, key=lambda k: (k[1], k[0])):
        when, _, points = geometry(city, day)
        value = np.asarray(gfs_cells(when, points), dtype=float)[:, 1:] / 100
        cubes.append(value)
        records.append(
            (
                city,
                day.isoformat(),
                events[city, day],
                target[city, day],
                baseline(value),
            )
        )
    table = pd.DataFrame(records, columns=["city", "day", "good", "residual", "v05"])
    order = table.sort_values(["city", "day"]).index
    OUT.mkdir(exist_ok=True, parents=True)
    tmp = OUT / "inputs.tmp.npz"
    np.savez(
        tmp,
        clouds=np.stack(cubes)[order],
        **{
            k: table.loc[order, k].to_numpy(
                dtype=str if k in ("city", "day") else float
            )
            for k in table
        },
    )
    tmp.replace(OUT / "inputs.npz")
    print("Matched evenings", len(table))


def load():
    with np.load(OUT / "inputs.npz", allow_pickle=False) as data:
        rows = pd.DataFrame(
            {k: data[k] for k in ["city", "day", "good", "residual", "v05"]}
        )
        return rows, data["clouds"]


if __name__ == "__main__":
    collect()
