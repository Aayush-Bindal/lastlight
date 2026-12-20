"""Research-only display scores. No change to the percentile or classifier."""

from math import ceil

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from .oof import KEY

HIGH = 0.8
RETAIN = 2 / 3


def realized(frame, group="city", value="residual"):
    """Training targets or evaluation labels. Never used at inference."""
    if not np.isfinite(frame[value]).all() or frame[group].isna().any():
        raise ValueError("Incomplete outcome")
    by = frame.groupby(group)[value]
    return ((by.rank(method="average") - 0.5) / by.transform("size")).to_numpy()


def checked(values):
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or not len(x) or not np.all((x >= 0) & (x <= 1)):
        raise ValueError("Expected scores in [0,1]")
    return x


def learn(rows):
    """Fit a one-parameter monotone discount to earlier out-of-fold forecasts."""
    if rows.duplicated(KEY).any() or set(rows.good) != {0, 1}:
        raise ValueError("Expected unique evenings and both labels")
    raw = checked(rows.saanjh)
    if not np.allclose((rows.event + rows.order) / 2, raw, rtol=0, atol=1e-9):
        raise ValueError("Inconsistent forecast index")
    y = realized(rows)
    rank = (rankdata(raw) - 0.5) / len(raw)
    delta = np.maximum(rank - raw, 0.0)
    # Solve min ||rank - w*delta - observed||² subject to 0<=w<=1.
    loss_opt = (
        float(np.clip(delta @ (rank - y) / (delta @ delta), 0, 1))
        if delta.any()
        else 0.0
    )
    # A true high stays above HIGH iff w <= (rank-HIGH)/delta.
    hits = (rank >= HIGH) & (rows.good.to_numpy() == 1)
    required = ceil(RETAIN * int(hits.sum()))
    if required == 0:
        raise ValueError("No high-scoring hits for estimating retention")
    limits = np.divide(
        rank - HIGH, delta, out=np.full_like(rank, np.inf), where=delta > 0
    )
    boundary = np.sort(limits[hits])[-required]
    weight = float(min(loss_opt, max(0, boundary - 1e-10)))
    levels, ix = np.unique(raw, return_index=True)
    return {
        "weight": weight,
        "unconstrained": loss_opt,
        "rows": len(raw),
        "hits": int(hits.sum()),
        "required": required,
        "through": str(rows.day.max()),
        "levels": levels.tolist(),
        "percentile": rank[ix].tolist(),
    }


def transform(mapping, values):
    """Compute a relative percentile and a distinct, more conservative index."""
    x = checked(values)
    w = mapping["weight"]
    if not 0 <= w <= 1:
        raise ValueError("Bad discount weight")
    p = np.interp(x, mapping["levels"], mapping["percentile"])
    return pd.DataFrame({"percentile": p, "adjusted": p - w * np.maximum(0, p - x)})


def compare(mapping, raw):
    output = transform(mapping, raw)
    # Comparison controls only. Neither is used for the adjusted forecast.
    p = output.percentile.to_numpy()
    return output.assign(
        flat=np.maximum(0, p - 0.10),
        unrestricted=p - mapping["unconstrained"] * np.maximum(0, p - checked(raw)),
    )


def heldout(inner, outer, *, location=False, forward=False):
    if not (location or forward):
        raise ValueError("Specify a holdout")
    if location and set(inner.city) & set(outer.city):
        raise ValueError("City leak")
    if forward and inner.day.max() >= outer.day.min():
        raise ValueError("Time leak")
    if len(inner.merge(outer, on=KEY)):
        raise ValueError("Shared calibration and test rows")
    mapping = learn(inner)
    estimate = compare(mapping, outer.saanjh)
    if "percentile" in outer:
        np.testing.assert_allclose(
            estimate.percentile, outer.percentile, atol=1e-9, rtol=0
        )
    base = outer[KEY + ["residual", "good", "saanjh"]].reset_index(drop=True)
    return base.join(estimate).assign(weight=mapping["weight"])
