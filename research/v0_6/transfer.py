"""Stress test on unseen cities AND later dates. Run after the main study."""

import json

import numpy as np
import pandas as pd
from archive_rows import OUT, load
from features import dataset
from model import features, fit, predict
from study import report
from train import fit as fit_previous
from train import inputs


def blocked(data):
    dates = sorted(data.day.unique())
    if len(dates) < 3:
        raise ValueError("Need at least three dates")
    cutoff = dates[len(dates) * 2 // 3]
    for city in sorted(data.city.unique()):
        train = (data.day < cutoff) & (data.city != city)
        test = (data.day >= cutoff) & (data.city == city)
        yield train, test


def run():
    data, clouds = load()
    x = features(clouds)
    old = dataset("gfs")
    cols = ["city", "day", "residual", "good"]
    pd.testing.assert_frame_equal(old[cols], data[cols], check_dtype=False)
    frames = []
    for fold, (train, test) in enumerate(blocked(data)):
        bundle = fit(x[train], data[train])
        scores = predict(bundle, x[test])
        previous = fit_previous(old[train])
        matrix = inputs(old[test])
        scores["boost"] = previous["boost"].predict_proba(matrix)[:, 1]
        scores["rank"] = previous["rank"].predict(matrix)
        frames.append(data[test].assign(fold=fold).join(scores))
        print("transfer", fold, len(data[train]), len(scores), flush=True)
    held = pd.concat(frames).reset_index(drop=True)
    held.to_csv(OUT / "transfer.csv", index=False)
    result = report(held)
    # No lookahead at the rest of the month's scores when deciding whether to flag.
    flag = held.saanjh >= 0.5
    result["screen"] = {
        "cut": 0.5,
        "flagged": int(flag.sum()),
        "hits": int(held.good[flag].sum()),
        "misses": int(held.good[~flag].sum()),
    }
    print(result["screen"], result["auc_differences"])
    if not np.isfinite(held[["boost", "rank", "saanjh"]]).all().all():
        raise ValueError("Nonfinite predictions")
    (OUT / "transfer.json").write_text(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    run()
