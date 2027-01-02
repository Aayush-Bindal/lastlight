"""Fixed solar geometry, two ridge heads for camera outcomes. No camera ID or compass bearing."""

import numpy as np
import pandas as pd

DISTANCE = np.array([0.0, 25.0, 75.0, 150.0, 250.0, 350.0])
HEIGHTS = np.array([1.5, 5.0, 10.0])
RADIUS = 6371.0


def intersection(altitude):
    """Approximate distance along a 4 degree rising ray to each cloud layer, in km."""
    slope = np.tan(np.deg2rad(altitude))
    return 2 * HEIGHTS / (np.sqrt(slope * slope + 2 * HEIGHTS / RADIUS) + slope)


def features(values, *, local=False):
    x = np.asarray(values, dtype=float)
    if (
        x.ndim != 3
        or x.shape[1:] != (16, 3)
        or not len(x)
        or not np.all((0 <= x) & (x <= 1))
    ):
        raise ValueError("Need 16 GFS cells with three valid layers per sunset")
    low, mid, high = x[:, 0].T
    out = {
        "low": low,
        "mid": mid,
        "high": high,
        "clear": 1 - x[:, 0].max(axis=1),
        "visible_upper": (1 - low) * np.maximum(mid, high),
        "broken": (1 - low) * 4 * high * (1 - high),
    }
    if local:
        return pd.DataFrame(out)
    paths = x[:, 1:].reshape(-1, 3, 5, 3)
    tracks = np.concatenate([np.repeat(x[:, None, :1, :], 3, axis=1), paths], axis=2)
    # Probe direct light shortly before sunset, using layer centre heights as proxies.
    distances = intersection(4)
    hi = np.searchsorted(DISTANCE, distances)
    w = (distances - DISTANCE[hi - 1]) / (DISTANCE[hi] - DISTANCE[hi - 1])
    k = np.arange(3)
    crossing = tracks[:, :, hi - 1, k] * (1 - w) + tracks[:, :, hi, k] * w
    direct = 1 - crossing.max(axis=2)
    # Trace light from the underside of a nearby cloud toward a setting sun.
    # At a negative angle the ray can descend into a lower layer or hit Earth.
    d = DISTANCE[1:]

    def light(layer, angle):
        height = HEIGHTS[layer] + d * np.tan(np.deg2rad(angle)) + d * d / (2 * RADIUS)
        if np.min(height) <= 0:
            return np.zeros_like(direct)
        layers = np.searchsorted([2.0, 7.0], height)
        blockers = paths[:, :, np.arange(5), layers] * (height <= 13.0)
        opening = 1 - blockers.max(axis=2)
        canvas = np.maximum(x[:, 0, layer, None], paths[:, :, 0, layer])
        foreground = 1 - np.maximum(low[:, None], paths[:, :, 0, 0])
        return canvas * foreground * opening

    for name, signal in {
        "direct": direct,
        "mid_lit": light(1, 0),
        "high_lit": light(2, 0),
        "mid_late": light(1, -2),
        "high_late": light(2, -2),
        "breaks": np.abs(np.diff(tracks, axis=2)).mean(axis=(2, 3)),
        "low_gap": 1 - paths[:, :, :2, 0].max(axis=2),
        "far_gap": 1 - paths[:, :, 2:, :2].max(axis=(2, 3)),
    }.items():
        out[name] = (signal[:, 0] * 2 + signal[:, 1] + signal[:, 2]) / 4
        out[name + "_range"] = np.ptp(signal, axis=1)
    return pd.DataFrame(out)


def fit(x, labels):
    """Equal site weights. Regress within-site midranks, with ties at the same rank."""
    if (
        len(x) != len(labels)
        or not x.index.equals(labels.index)
        or labels.duplicated(["site", "day"]).any()
    ):
        raise ValueError("Unmatched training rows")
    groups = labels.groupby("site")
    size = groups.day.transform("size").to_numpy()[:, None]
    y = (groups[["shift", "peak"]].rank().to_numpy() - 0.5) / size
    if not np.isfinite(y).all() or np.min(size) < 20:
        raise ValueError("Insufficient training observations")
    weight = 1 / size
    weight /= weight.sum()
    a = x.to_numpy()
    mean = (a * weight).sum(axis=0)
    scale = np.maximum(0.05, np.sqrt(((a - mean) ** 2 * weight).sum(axis=0)))
    z = (a - mean) / scale
    coef = np.linalg.solve(
        z.T @ (weight * z) + 0.5 * np.eye(z.shape[1]), z.T @ (weight * (y - 0.5))
    )
    return {
        "columns": list(x),
        "mean": mean.tolist(),
        "scale": scale.tolist(),
        "coef": coef.tolist(),
    }


def predict(model, values, *, local=False):
    x = features(values, local=local)
    if list(x) != model["columns"]:
        raise ValueError("Feature mismatch")
    z = (x.to_numpy() - model["mean"]) / model["scale"]
    heads = np.clip(0.5 + z @ np.array(model["coef"]), 0, 1)
    return heads.mean(axis=1)
