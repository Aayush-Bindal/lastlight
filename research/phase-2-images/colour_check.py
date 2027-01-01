"""How much information about the Brown beauty label survives spatial averaging?"""

import json

import numpy as np
import pandas as pd
from images import OUT
from judge import compare

METHODS = ["mean_heat", "warm", "sat", "vision"]


def mean_heat(features):
    # Recover mean channels of the upper crop from three linear statistics
    # already stored by images.region. Values are scaled to [0, 1].
    rb, green = features.redblue, features.green
    b = features.light - (0.299 + 0.587 / 2) * rb - 0.587 * green
    r = b + rb
    g = green + (r + b) / 2
    peak = np.maximum(np.maximum(r, g), b)
    return (
        np.maximum(0, r - (g + b) / 2) / (40 / 255 + peak) * np.minimum(1, peak * 2.55)
    )


def report(rows):
    counts, rates = [], []
    for _, group in rows.groupby("camera"):
        n, score = compare(group, 0, METHODS)
        if n:
            counts.append(n)
            rates.append(score)
    scores = np.stack(rates)
    rng = np.random.default_rng(42)
    draws = scores[rng.integers(len(scores), size=(2000, len(scores)))].mean(1)
    visible = rows.warm >= 0.10
    return {
        "frames": len(rows),
        "cameras": len(scores),
        "pairs": sum(counts),
        "warm_area_ge_10pct": int(visible.sum()),
        "warm_area_but_no_mean_heat": int((visible & (rows.mean_heat == 0)).sum()),
        "agreement": dict(zip(METHODS, scores.mean(0).tolist())),
        "delta_vs_mean_95": {
            name: np.quantile(draws[:, i] - draws[:, 0], [0.025, 0.975]).tolist()
            for i, name in enumerate(METHODS)
            if i
        },
    }


def main():
    held = pd.read_csv(OUT / "held-out.csv", dtype={"camera": str})
    features = pd.read_json(OUT / "features.jsonl", lines=True, dtype=False)
    if set(held.name) != set(features.name):
        raise ValueError("Brown study cohorts differ")
    features["mean_heat"] = mean_heat(features)
    rows = held.merge(features[["name", "mean_heat"]], on="name", validate="one_to_one")
    twilight = rows[rows.twilight > 0.8]
    if (
        len(twilight) != 440
        or not np.isfinite(twilight[METHODS + ["beauty"]]).all().all()
    ):
        raise ValueError("Incomplete Brown twilight cohort")
    result = json.dumps(report(twilight), indent=2, allow_nan=False)
    (OUT / "colour-check.json").write_text(result + "\n", encoding="utf8")
    print(result)


if __name__ == "__main__":
    main()
