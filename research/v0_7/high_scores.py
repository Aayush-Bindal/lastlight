"""Compare high-score errors on forecast data. All outputs remain local."""

import json
from hashlib import sha256

import numpy as np
import pandas as pd

from research.sky_study.common import save

from . import calibrate as v6
from .adjust import HIGH, checked, heldout, learn, realized
from .fetch import DATA, OUT
from .oof import CACHE, KEY

METHODS = ("percentile", "adjusted", "flat", "unrestricted")
BUNDLE = CACHE / "mapping.json"


def performance(df, methods=METHODS):
    y = checked(df.actual)
    event = df.good.to_numpy() == 1
    if not event.any() or event.all():
        raise ValueError("Missing class")
    results = {}
    for method in methods:
        s = checked(df[method])
        errors = s - y
        scores = {
            "mean": float(s.mean()),
            "mae": float(np.abs(errors).mean()),
            "rmse": float(np.sqrt((errors**2).mean())),
            "positive_gap": float(s[event].mean() - s[~event].mean()),
            "thresholds": {},
        }
        for threshold in (0.7, HIGH, 0.9):
            called = s >= threshold
            tp = int((event & called).sum())
            scores["thresholds"][str(round(threshold * 100))] = {
                "called": int(called.sum()),
                "hits": tp,
                "false": int((~event & called).sum()),
                "missed": int((event & ~called).sum()),
                "precision": tp / int(called.sum()) if called.any() else None,
                "recall": tp / int(event.sum()),
                "below_median": int((called & (y < 0.5)).sum()),
            }
        results[method] = scores
    # Resample entire calendar weeks jointly across locations, keeping the forecasts fixed.
    weeks = (pd.to_datetime(df.day) - pd.Timestamp(df.day.min())).dt.days // 7
    blocks = pd.DataFrame({k: np.abs(df[k] - y) for k in methods}).groupby(weeks).sum()
    blocks["n"] = df.groupby(weeks).size()
    a = blocks.to_numpy()
    samples = a[np.random.default_rng(627).integers(len(a), size=(2000, len(a)))].sum(
        axis=1
    )
    adjusted = methods.index("adjusted")
    ci = {
        k: np.quantile(
            (samples[:, adjusted] - samples[:, i]) / samples[:, -1], [0.025, 0.975]
        ).tolist()
        for i, k in enumerate(methods)
        if k != "adjusted"
    }
    return {
        "n": len(y),
        "events": int(event.sum()),
        "methods": results,
        "mae_change_ci": ci,
    }


def report(name, frame):
    rec = performance(frame)
    print(name, rec["n"], "event", rec["events"], flush=True)
    for key, s in rec["methods"].items():
        a = s["thresholds"]["80"]
        print(
            " ",
            key,
            "MAE",
            round(s["mae"] * 100, 2),
            "RMSE",
            round(s["rmse"] * 100, 2),
            "false",
            a["false"],
            "hits",
            a["hits"],
            "90+",
            s["thresholds"]["90"]["called"],
        )
    return rec


def previous(name, source):
    prefix = "" if name == "single" else "temporal-"
    return pd.read_csv(DATA / "saanjh-0.6" / f"{prefix}{source}.csv")


def validate(rows, truth):
    for df in (rows, truth):
        if df.duplicated(KEY).any():
            raise ValueError("Duplicate forecasts")
    cols = v6.TARGETS
    pd.testing.assert_frame_equal(
        rows[cols].sort_values(KEY).reset_index(drop=True),
        truth[cols].sort_values(KEY).reset_index(drop=True),
        check_dtype=False,
    )


def evaluations(name, truth):
    future = previous(name, "future")
    validate(future, truth[truth.day.isin(sorted(truth.day.unique())[60:])])
    cities = previous(name, "cities")
    validate(cities, truth)
    region = pd.read_csv(OUT / f"{name}-regional.csv")
    validate(region, truth[truth.day.isin(sorted(truth.day.unique())[120:])])
    # All dates in the city-only test are predicted without the test city.
    site_only = []
    both = []
    for city in sorted(truth.city.unique()):
        inner = pd.read_csv(CACHE / f"{name}-{city}.csv")
        validate(inner, future[future.city != city])
        site_only.append(heldout(inner, cities[cities.city == city], location=True))
        test = region[region.city == city]
        both.append(
            heldout(
                inner[inner.day < region.day.min()], test, location=True, forward=True
            )
        )
    # Use expanding earlier forecasts as a reference, with all cities represented.
    later = []
    for i in (1, 2, 3):
        later.append(
            heldout(future[future.fold < i], future[future.fold == i], forward=True)
        )
    protocols = {"transfer": both, "cities": site_only, "later": later}
    results = {}
    for method, parts in protocols.items():
        df = pd.concat(parts, ignore_index=True)
        if df.duplicated(KEY).any():
            raise ValueError("Repeated test row")
        # Ground truth is a within-city rank among scored dates of this test.
        df["actual"] = realized(df)
        results[method] = report(name + " " + method, df)
        df.to_csv(CACHE / f"{name}-{method}.csv", index=False)
    # Fit the replay model separately after evaluating all protocols.
    return results, learn(future)


def read_mapping(digest):
    data = BUNDLE.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("Mapping changed")
    return json.loads(data)


def run():
    rows, _ = v6.load()
    if len(rows) != 1791 or rows.day.max() != "2016-05-31" or rows.city.nunique() != 10:
        raise ValueError("Unexpected reference cohort")
    results, mappings = {}, {}
    for name in v6.VARIANTS:
        results[name], mappings[name] = evaluations(name, rows)
        print(
            name,
            "w",
            mappings[name]["weight"],
            "optimum",
            mappings[name]["unconstrained"],
            flush=True,
        )
    save(CACHE / "stanford.json", results)
    save(BUNDLE, mappings)
    print("Frozen mapping", sha256(BUNDLE.read_bytes()).hexdigest())


if __name__ == "__main__":
    run()
