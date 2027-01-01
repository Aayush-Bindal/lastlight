"""Additional evaluation with fresh winter dates and an hour either side of sunset."""

import argparse
from hashlib import sha256
from itertools import combinations
from statistics import mean

import numpy as np
import pandas as pd

from research.sky_study.common import save

from .camera_model import FREEZE, SCORES, compare, inputs, predict, train, verified
from .fetch import CUTOFF, DAYS, OUT, WINTER
from .outcomes import AIRPORTS, CAMERAS, changes, outcome

LOCK = OUT / "winter-frozen.json"
KEYS = [(site, day) for day in WINTER for site in CAMERAS]
AIRPORT_KEYS = [
    (site, day) for day in DAYS + WINTER if day >= CUTOFF for site in AIRPORTS
]
AIRPORT_LOCK = OUT / "airports-frozen.json"
METHODS = SCORES + ["change_weather", "change"]


def target(site, day):
    values = changes(site, day)
    return mean(values) if values else None


def freeze(digest, airports=False):
    if airports:
        previous = verified(LOCK, digest)
        original_digest = previous["parent"]
        models, counts = previous["models"], previous["counts"]
        keys, path = AIRPORT_KEYS, AIRPORT_LOCK
    else:
        original_digest = digest
        models, counts = train(target)
        keys, path = KEYS, LOCK
    original = verified(FREEZE, original_digest)
    x = inputs(keys)
    first = predict(original["models"], x)
    second = predict(models, x)
    predictions = (
        x[["site", "day"]]
        .join(first)
        .assign(change_weather=second.weather, change=second.v07)
    )
    save(
        path,
        {
            "parent": digest,
            "models": models,
            "counts": counts,
            "forecasts": predictions.to_dict("records"),
        },
    )
    print("Training", counts, "Forecasts", len(predictions))
    print("Evaluate with --evaluate", sha256(path.read_bytes()).hexdigest())


def intervals(frame, comparisons=("temporal", "v07", "open")):
    # Reuse resampled calendar weeks across all locations and model comparisons.
    # A repeated evening cannot form a comparable pair with itself.
    weeks = (pd.to_datetime(frame.day) - pd.Timestamp(frame.day.min())).dt.days // 7
    n = weeks.max() + 1
    counts = np.random.default_rng(306).multinomial(n, np.full(n, 1 / n), size=2000)
    deltas = []
    for _, g in frame.groupby("site"):
        y = g.target.to_numpy()
        i, j = np.triu_indices(len(g), 1)
        diff = np.sign(y[i] - y[j])
        week = weeks.loc[g.index].to_numpy()
        weight = counts[:, week[i]] * counts[:, week[j]] * (diff != 0)
        total = weight.sum(axis=1)
        if not np.any(total):
            return None

        forecasts = g[["change", *comparisons]].to_numpy()
        credits = (np.sign(forecasts[i] - forecasts[j]) * diff[:, None] + 1) / 2
        contrasts = credits[:, :1] - credits[:, 1:]
        deltas.append((weight @ contrasts) / np.where(total, total, np.nan)[:, None])
    estimates = np.mean(deltas, axis=0)
    valid = estimates[np.isfinite(estimates).all(axis=1)]
    if len(valid) < 1000:
        return None
    return dict(
        draws=len(valid),
        **{
            k: np.quantile(valid[:, i], [0.025, 0.975]).tolist()
            for i, k in enumerate(comparisons)
        },
    )


def evaluate(digest, airports=False):
    keys, path, prefix = (
        (AIRPORT_KEYS, AIRPORT_LOCK, "airports") if airports else (KEYS, LOCK, "winter")
    )
    frozen = verified(path, digest)
    df = pd.DataFrame(frozen["forecasts"])
    if (
        list(zip(df.site, df.day)) != [(s, str(d)) for s, d in keys]
        or not np.isfinite(df[METHODS]).all().all()
    ):
        raise ValueError("Incomplete predictions")
    observations = [changes(s, d) for s, d in keys]
    df["target"] = [mean(v) if v else None for v in observations]
    df["warm"] = [outcome(s, d) for s, d in keys]
    result = {}
    for site, group in df.groupby("site"):
        g = group.dropna(subset=["target"])
        cameras = np.asarray([observations[i] for i in g.index])
        agreement = [
            compare(a, b)["agreement"]
            for a, b in combinations(cameras.T, 2)
            if np.ptp(a) > 0 and np.ptp(b) > 0
        ]
        warm = group.dropna(subset=["warm"])

        def scores(rows, key):
            return (
                {k: compare(rows[key], rows[k]) for k in METHODS}
                if len(rows) >= 3 and rows[key].nunique() > 1
                else {}
            )

        result[site] = {
            "n": len(g),
            "unique": g.target.nunique(),
            "between_views": mean(agreement) if agreement else None,
            "change": scores(g, "target"),
            "warm": scores(warm, "warm"),
            "warm_count": len(warm),
        }
        print(
            site,
            len(g),
            result[site]["between_views"],
            {k: round(v["agreement"], 3) for k, v in result[site]["change"].items()},
        )
    if any(not site["change"] for site in result.values()):
        raise ValueError("Not enough winter outcomes")
    avg = {
        k: mean(s["change"][k]["agreement"] for s in result.values()) for k in METHODS
    }
    ci = intervals(df.dropna(subset=["target"]))
    print("Equal-site means", avg, "Intervals", ci)
    save(
        OUT / f"{prefix}-results.json",
        {"frozen": digest, "sites": result, "means": avg, "intervals": ci},
    )
    df.to_csv(OUT / f"{prefix}-pairs.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--freeze", metavar="PARENT_SHA256")
    action.add_argument("--evaluate", metavar="PREDICTIONS_SHA256")
    parser.add_argument("--airports", action="store_true")
    args = parser.parse_args()
    if args.freeze:
        freeze(args.freeze, args.airports)
    else:
        evaluate(args.evaluate, args.airports)
