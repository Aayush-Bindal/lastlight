"""Experimental Saanjh 0.6. Only the 16 by 3 cloud field enters prediction."""

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor

VERSION = "0.6-research"
LAYERS = ("low", "mid", "high")


def field(cells):
    """Site, then centre, left and right paths, each outward from 25 to 350 km."""
    try:
        values = np.array([[cell[k] for k in LAYERS] for cell in cells], dtype=float)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Expected low, mid and high cloud fractions") from error
    validate(values[None])
    return values


def validate(x):
    if x.ndim != 3 or x.shape[1:] != (16, 3) or not len(x):
        raise ValueError("Need 16 locations with three cloud layers per evening")
    if not np.isfinite(x).all() or (x < 0).any() or (x > 1).any():
        raise ValueError("Expected finite cloud fractions between 0 and 1")


def features(clouds):
    x = np.asarray(clouds, dtype=float)
    validate(x)
    # Preserve the pairing between a possible reflector and its own corridor.
    # Left/right labels do not carry meaning. Distances and layers do.
    paths = x[:, 1:].reshape(-1, 3, 5, 3)
    near, far = paths[:, :, :2], paths[:, :, 2:]
    out = {}
    for i, key in enumerate(LAYERS):
        local = x[:, 0, i]
        along = paths[:, :, :, i]
        out[key] = local
        out[key + "_near"] = near[:, :, :, i].mean((1, 2))
        out[key + "_far"] = far[:, :, :, i].mean((1, 2))
        out[key + "_variation"] = along.std((1, 2))
        out[key + "_edge"] = np.abs(np.diff(along, axis=2)).mean((1, 2))
        out[key + "_change"] = out[key + "_far"] - local
        barrier = along.max(axis=2)
        out[key + "_best_path"] = barrier.min(1)
        out[key + "_path_spread"] = np.ptp(barrier, axis=1)

    # Overlap and opening proxies, not measured optical transmission.
    exposed = (1 - x[:, 0, 0])[:, None]
    gap = 1 - paths[:, :, :, 0].max(2)
    near_gap = 1 - near[:, :, :, 0].max(2)
    far_gap = 1 - far[:, :, :, :2].max((2, 3))
    upper = np.maximum(near[:, :, :, 1], near[:, :, :, 2]).mean(2)
    overhead = np.maximum(x[:, 0, 1], x[:, 0, 2])[:, None]
    for name, value in {
        "open": exposed * gap,
        "horizon": near_gap * far_gap,
        "overhead": exposed * overhead * gap,
        "lit_edge": exposed * upper * far_gap,
        "broken": exposed * upper * (1 - upper),
        "clearing": exposed * (far_gap - near_gap),
    }.items():
        out[name + "_mean"] = value.mean(1)
        out[name + "_best"] = value.max(1)
    return pd.DataFrame(out)


def fit(x, labels, seeds=(16, 47, 93)):
    if (
        len(x) != len(labels)
        or not np.isfinite(labels[["residual", "good"]]).all().all()
    ):
        raise ValueError("Missing training targets")
    # Recompute position using only the training dates of each city.
    groups = labels.groupby("city").residual
    position = (groups.rank(method="average") - 0.5) / groups.transform("size")
    models = []
    for seed in seeds:
        params = {
            "iterations": 120,
            "learning_rate": 0.055,
            "depth": 4,
            "l2_leaf_reg": 4,
            "random_seed": seed,
            "verbose": False,
            "thread_count": 2,
            "allow_writing_files": False,
        }
        event = CatBoostClassifier(**params).fit(x, labels.good.to_numpy())
        order = CatBoostRegressor(**params).fit(x, position.to_numpy())
        models.append((event, order))
    return {"version": VERSION, "features": list(x.columns), "models": models}


def predict(bundle, x):
    if bundle["version"] != VERSION or list(x.columns) != bundle["features"]:
        raise ValueError("Incompatible weather model or columns")
    event = np.mean(
        [a.predict_proba(x, thread_count=2)[:, 1] for a, _ in bundle["models"]], axis=0
    )
    order = np.mean(
        [b.predict(x, thread_count=2) for _, b in bundle["models"]], axis=0
    ).clip(0, 1)
    # Equal utility for identifying standout activity and ranking ordinary evenings.
    return pd.DataFrame(
        {"event": event, "order": order, "saanjh": 0.5 * (event + order)}, index=x.index
    )
