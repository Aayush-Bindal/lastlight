"""Development check with two adjacent forecasts from one GFS initialization."""

import json
from datetime import UTC, date, datetime, time

import numpy as np
import pandas as pd
from archive_rows import OUT, load
from features import geometry, grid_cells
from model import features, fit, predict
from study import KEYS, intervals, report, save_model
from train import splits
from transfer import blocked


def windows(data, cubes):
    earlier, later, hours = [], [], []
    ordered = data.sort_values("day").index
    for i in ordered:
        row = data.loc[i]
        day = date.fromisoformat(row.day)
        when, _, points = geometry(row.city, day)
        cycle = datetime.combine(day, time(12), UTC)
        lead = (when - cycle).total_seconds() / 3600
        first, second = [
            np.asarray(grid_cells(day, h, points), float)[:, 1:] / 100 for h in (12, 18)
        ]
        if not np.array_equal(cubes[i], first if lead < 12 else second):
            raise ValueError("Different cycle or point order")
        earlier.append(first)
        later.append(second)
        hours.append(lead)
    order = np.argsort(ordered.to_numpy())
    return temporal_features(
        np.array(earlier)[order], np.array(later)[order], np.array(hours)[order]
    )


def temporal_features(first, second, hours):
    if (
        first.shape != second.shape
        or hours.shape != (len(first),)
        or not np.all((hours >= 6) & (hours < 18))
    ):
        raise ValueError("Need matching GFS blocks spanning sunset")
    # Forecasts average +6 to +12 and +12 to +18. Interpolate their midpoints.
    weight = np.clip((hours - 9) / 6, 0, 1)[:, None, None]
    early, late = features(first), features(second)
    x = features((1 - weight) * first + weight * second)
    for name in (
        "low",
        "mid",
        "high",
        "low_near",
        "mid_near",
        "high_near",
        "low_far",
        "mid_far",
        "high_far",
        "open_mean",
        "lit_edge_mean",
    ):
        x["delta_" + name] = late[name] - early[name]
    return x


def run():
    data, cubes = load()
    x = windows(data, cubes)
    results = {}
    for protocol in ["future", "cities", "transfer"]:
        held = pd.read_csv(
            OUT / f"{protocol}.csv",
            converters={
                k: float for k in ("saanjh", "v05", "boost", "rank", "residual")
            },
        )
        frames = []
        subsets = (
            ((data[a], data[b]) for a, b in blocked(data))
            if protocol == "transfer"
            else splits(data, protocol)
        )
        for fold, (train, test) in enumerate(subsets):
            trained = fit(x.loc[train.index], train)
            s = predict(trained, x.loc[test.index])
            frames.append(test[["city", "day"]].assign(fold=fold).join(s))
        both = (
            held[KEYS + ["good", "residual", "v05", "boost", "rank", "saanjh"]]
            .rename(columns={"saanjh": "single"})
            .merge(pd.concat(frames), on=KEYS, validate="one_to_one", how="left")
        )
        if both.saanjh.isna().any():
            raise ValueError("Missing temporal prediction")
        both.to_csv(OUT / f"temporal-{protocol}.csv", index=False)
        print("Two windows", protocol, flush=True)
        results[protocol] = report(both)
        delta = intervals(both, ["saanjh", "single"])["single"]
        print("vs single", delta, flush=True)
        results[protocol]["auc_differences"]["single"] = delta
    save_model(x, data, "temporal.joblib")
    (OUT / "temporal.json").write_text(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    run()
