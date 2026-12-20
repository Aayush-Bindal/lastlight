"""A local weather-to-camera model. Write test predictions before reading outcomes."""

import argparse
import json
from functools import lru_cache
from hashlib import sha256

import joblib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from research.sky_study.common import save

from . import calibrate as v6
from .fetch import DATA, OUT
from .fields import windows
from .outcomes import LOCATIONS, TRAIN, outcome, schedule

# Fixed before looking at test outcomes. Inputs are unitless forecast fractions.
WEATHER = [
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
    "horizon_mean",
    "lit_edge_mean",
    "broken_mean",
    "low_edge",
    "delta_low",
    "delta_mid",
    "delta_high",
]
MODELS = {"weather": WEATHER, "v07": WEATHER + ["single", "temporal"]}
SCORES = ["open", "broken", "single", "temporal", *MODELS]
FREEZE = OUT / "frozen.json"


@lru_cache
def original(variant):
    path = {"single": "weather", "temporal": "temporal"}[variant]
    bundle = joblib.load(DATA / "saanjh-0.6" / f"{path}.joblib")
    if bundle.get("rows") != 1791 or bundle.get("through") != "2016-05-31":
        raise ValueError("Unexpected US training set")
    return bundle


def design(single, temporal):
    if not single.index.equals(temporal.index):
        raise ValueError("Window mismatch")
    x = temporal[WEATHER].copy()
    for key, frame in zip(v6.VARIANTS, (single, temporal), strict=True):
        x[key] = v6.predict(original(key), frame).saanjh
    p = x[["low", "mid", "high"]].max(axis=1)
    x["open"] = 1 - p
    x["broken"] = 4 * p * (1 - p)
    return x


def inputs(keys, opposite=False):
    first, second, hours = map(
        np.array,
        zip(*(windows(LOCATIONS[s], d, opposite) for s, d in keys), strict=True),
    )
    single = v6.features(np.where((hours < 12)[:, None, None], first, second))
    temporal = v6.temporal.temporal_features(first, second, hours)
    return design(single, temporal).assign(
        site=[s for s, _ in keys], day=[str(d) for _, d in keys]
    )


def matrix(frame, names):
    x = frame[names].to_numpy(dtype=float)
    if not np.isfinite(x).all():
        raise ValueError("Missing value")
    return x


def fit(frame, names):
    # Enforce time and site isolation even if called outside the main program.
    allowed = {(s, str(d)) for s, d in schedule(True)}
    if (
        not set(zip(frame.site, frame.day)) <= allowed
        or frame.duplicated(["site", "day"]).any()
        or set(frame.site) != set(TRAIN)
        or not np.isfinite(frame.target).all()
    ):
        raise ValueError("Invalid training cohort")
    groups = frame.groupby("site").target
    y = ((groups.rank(method="average") - 0.5) / groups.transform("size")).to_numpy()
    x = matrix(frame, names)
    center = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0), 1e-6)
    z = (x - center) / scale
    penalty = 0.5 * len(z) * np.eye(len(names))
    w = np.linalg.solve(z.T @ z + penalty, z.T @ (y - 0.5))
    return {
        "columns": names,
        "center": center.tolist(),
        "scale": scale.tolist(),
        "weights": w.tolist(),
    }


def predict(models, frame):
    out = frame[["open", "broken", "single", "temporal"]].copy()
    for k, names in MODELS.items():
        m = models[k]
        if names != m["columns"]:
            raise ValueError("Wrong feature order")
        z = (matrix(frame, names) - m["center"]) / m["scale"]
        out[k] = np.clip(0.5 + z @ m["weights"], 0, 1)
    return out


def train(target):
    keys = list(schedule(True))
    training = (
        inputs(keys)
        .assign(target=[target(s, d) for s, d in keys])
        .dropna(subset=["target"])
    )
    counts = training.groupby("site").size().to_dict()
    if min(counts.values()) < 30:
        raise ValueError("Insufficient camera data")
    return {k: fit(training, names) for k, names in MODELS.items()}, counts


def freeze():
    models, counts = train(outcome)
    test = list(schedule(False))
    x = inputs(test)
    forecasts = x[["site", "day"]].join(predict(models, x))
    # Reverse paths extending east from Calgary exceed our grid.
    reverse = [k for k in test if k[0] != "calgary"]
    other = inputs(reverse, True)
    other = other[["site", "day"]].assign(opposite=predict(models, other).v07)
    save(
        FREEZE,
        {
            "models": models,
            "counts": counts,
            "forecasts": forecasts.to_dict("records"),
            "control": other.to_dict("records"),
        },
    )
    print("Training", counts, "Forecasts", len(test))
    print("Evaluate with --evaluate", sha256(FREEZE.read_bytes()).hexdigest())


def compare(observed, predicted):
    a, b = np.asarray(observed), np.asarray(predicted)
    if (
        len(a) < 3
        or len(a) != len(b)
        or not (np.isfinite(a).all() and np.isfinite(b).all())
    ):
        raise ValueError("Incomplete comparison")
    i, j = np.triu_indices(len(a), 1)
    mask = a[i] != a[j]
    if not mask.any():
        raise ValueError("No comparable evenings")
    product = np.sign(a[i] - a[j]) * np.sign(b[i] - b[j])
    return {
        "pairs": int(mask.sum()),
        "agreement": float((1 + product[mask].mean()) / 2),
        "rho": float(spearmanr(a, b).statistic) if np.ptp(b) > 0 else None,
    }


def verified(path, digest):
    blob = path.read_bytes()
    if sha256(blob).hexdigest() != digest:
        raise ValueError("Predictions changed")
    return json.loads(blob)


def evaluate(digest):
    frozen = verified(FREEZE, digest)
    test = list(schedule(False))
    df = pd.DataFrame(frozen["forecasts"])
    control = pd.DataFrame(frozen["control"])
    if list(zip(df.site, df.day)) != [(s, str(d)) for s, d in test] or list(
        zip(control.site, control.day)
    ) != [(s, str(d)) for s, d in test if s != "calgary"]:
        raise ValueError("Changed holdout")
    df = df.merge(control, how="left", on=["site", "day"], validate="one_to_one")
    matrix(df, SCORES)
    df["target"] = [outcome(s, d) for s, d in test]
    reports = {}
    for site, group in df.groupby("site"):
        matched = group.dropna(subset=["target"])
        cols = SCORES + ([] if site == "calgary" else ["opposite"])
        record = (
            {k: compare(matched.target, matched[k]) for k in cols}
            if len(matched) >= 3 and matched.target.nunique() > 1
            else {}
        )
        reports[site] = {
            "scheduled": len(group),
            "matched": len(matched),
            "scores": record,
        }
        print(
            site,
            len(matched),
            {
                k: (
                    round(v["agreement"], 3),
                    round(v["rho"], 3) if v["rho"] is not None else None,
                )
                for k, v in record.items()
            },
        )
    save(OUT / "camera-results.json", {"frozen": digest, "sites": reports})
    df.to_csv(OUT / "camera-pairs.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--freeze", action="store_true")
    action.add_argument("--evaluate", metavar="SHA256")
    args = parser.parse_args()
    if args.freeze:
        freeze()
    else:
        evaluate(args.evaluate)
