"""Nested time and region tests for the two v0.6 forecasts.

Keep the old index, a relative percentile and a calibrated probability distinct.
All input rows are from the Stanford experiment, never camera or Patiala data.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit
from scipy.stats import rankdata

from research.sky_study.common import save

from .fetch import DATA, OUT

V6 = Path(__file__).resolve().parents[1] / "v0_6"
sys.path.insert(0, str(V6))
import temporal
from archive_rows import load
from model import features, fit, predict

VARIANTS = ("single", "temporal")
TARGETS = ["city", "day", "good", "residual"]
BASE_RATE = 0.15  # Part of Stanford's event definition, fixed before fitting.


def design(scores):
    event, order = scores["event"].to_numpy(), scores["order"].to_numpy()
    x = np.column_stack((event, order))
    if not (np.isfinite(x).all() and ((0 <= x) & (x <= 1)).all()):
        raise ValueError("Invalid scores")
    return np.column_stack(
        [np.ones(len(x)), logit(event.clip(0.0001, 0.9999)), (order - 0.5) * 4]
    )


def calibrator(rows):
    """Regularized logistic stacking. Shrink towards the original event forecast."""
    x = design(rows)
    y = rows.good.to_numpy()
    if set(y) != {0, 1} or rows.duplicated(["city", "day"]).any():
        raise ValueError("Invalid calibration cohort")
    anchor = np.array([0.0, 1.0, 0.0])

    def loss(w):
        z = x @ w
        return np.sum(np.logaddexp(0, z) - y * z) + 2 * np.sum(
            (w - anchor) ** 2
        ), x.T @ (expit(z) - y) + 4 * (w - anchor)

    res = minimize(
        loss,
        anchor,
        jac=True,
        method="L-BFGS-B",
        bounds=[(None, None), (0, None), (0, None)],
    )
    if not res.success:
        raise ValueError(res.message)
    ref = np.asarray(rows.saanjh)
    if not np.allclose(ref, rows[["event", "order"]].mean(axis=1)):
        raise ValueError("Incorrect index")
    unique, indices = np.unique(ref, return_index=True)
    pct = (rankdata(ref, method="average") - 0.5) / len(ref)

    # A second, exploratory fit cannot move the baseline as seasons change.
    def anchored_loss(slope):
        z = logit(BASE_RATE) + slope * (x[:, 1] - logit(BASE_RATE))
        return np.sum(np.logaddexp(0, z) - y * z)

    slope = minimize_scalar(anchored_loss, method="bounded", bounds=(0, 1))
    if not slope.success:
        raise ValueError(slope.message)
    return {
        "coefficients": res.x.tolist(),
        "slope": float(slope.x),
        "levels": unique.tolist(),
        "percentile": pct[indices].tolist(),
        "count": len(y),
    }


def apply(cal, raw):
    x = design(raw)
    # Monotone interpolation. No test-period ranking or re-centring.
    score = (raw.event.to_numpy() + raw.order.to_numpy()) / 2
    anchored = expit(logit(BASE_RATE) + cal["slope"] * (x[:, 1] - logit(BASE_RATE)))
    return raw.assign(
        probability=expit(x @ cal["coefficients"]),
        anchored=anchored,
        percentile=np.interp(score, cal["levels"], cal["percentile"]),
    )


def earlier_folds(rows, omit):
    dates = sorted(rows.day.unique())
    if len(dates) != 180:
        raise ValueError("Changed benchmark")
    pool = rows.city != omit
    for n in (60, 90):
        yield pool & (rows.day < dates[n]), pool & rows.day.isin(dates[n : n + 30])
    yield (
        pool & (rows.day < dates[120]),
        (~pool if omit else pool) & (rows.day >= dates[120]),
    )


def crossfit(rows, matrix, omit):
    parts = []
    for train, test in earlier_folds(rows, omit):
        if rows.day[train].max() >= rows.day[test].min():
            raise ValueError("Time leak")
        bundle = fit(matrix[train], rows[train])
        parts.append(rows.loc[test, TARGETS].join(predict(bundle, matrix[test])))
    inner = pd.concat(parts[:2])
    outer = parts[-1]
    if inner.day.max() >= outer.day.min() or (omit and omit in set(inner.city)):
        raise ValueError("Overlapping calibration")
    return apply(calibrator(inner), outer)


def metrics(df):
    y = df.good.to_numpy()
    if set(y) != {0, 1}:
        raise ValueError("Both outcomes needed")
    out = {}
    for k in ["event", "probability", "anchored", "saanjh", "percentile"]:
        p = df[k].to_numpy()
        pos = y == 1
        n = pos.sum()
        rec = {
            "mean": float(p.mean()),
            "gap": float(p[pos].mean() - p[~pos].mean()),
            "auc": float(
                (rankdata(p)[pos].sum() - n * (n + 1) / 2) / (n * (len(p) - n))
            ),
        }
        if k in ("event", "probability", "anchored"):
            q = p.clip(1e-8, 1 - 1e-8)
            residuals = np.bincount(np.minimum(9, (p * 10).astype(int)), weights=p - y)
            rec.update(
                brier=float(np.mean((p - y) ** 2)),
                log_loss=float(-np.mean(y * np.log(q) + (1 - y) * np.log1p(-q))),
                ece=float(np.abs(residuals).sum() / len(y)),
            )
        out[k] = rec
    return out


def uncertainty(df, key):
    # Pooled Brier difference with whole calendar weeks resampled together.
    weeks = (pd.to_datetime(df.day) - pd.to_datetime(df.day).min()).dt.days // 7
    delta = (df[key] - df.good) ** 2 - (df.event - df.good) ** 2
    blocks = delta.groupby(weeks).agg(["sum", "size"]).to_numpy()
    draws = blocks[
        np.random.default_rng(811).integers(len(blocks), size=(2000, len(blocks)))
    ].sum(axis=1)
    return np.quantile(draws[:, 0] / draws[:, 1], [0.025, 0.975]).tolist()


def summary(df):
    cities = {k: metrics(g) for k, g in df.groupby("city")}
    per_city = pd.json_normalize(list(cities.values())).mean().round(5).to_dict()
    methods = ("probability", "anchored")
    return {
        "rows": len(df),
        "positives": int(df.good.sum()),
        "start": df.day.min(),
        "end": df.day.max(),
        "city_mean": per_city,
        "pooled": metrics(df),
        "brier_change_ci": {k: uncertainty(df, k) for k in methods},
        "cities_improved": {
            k: sum(m[k]["brier"] < m["event"]["brier"] for m in cities.values())
            for k in methods
        },
        "by_city": cities,
    }


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, cubes = load()
    if len(rows) != 1791 or rows.day.max() > "2016-05-31" or rows.city.nunique() != 10:
        raise ValueError("Unexpected training cohort")
    for variant, matrix in zip(
        VARIANTS, (features(cubes), temporal.windows(rows, cubes)), strict=True
    ):
        site_tests = []
        for city in sorted(rows.city.unique()):
            site_tests.append(crossfit(rows, matrix, city))
            print(variant, city, flush=True)
        for name, held in [
            ("regional", pd.concat(site_tests)),
            ("later", crossfit(rows, matrix, None)),
        ]:
            if name == "regional":
                previous = (
                    "temporal-transfer.csv" if variant == "temporal" else "transfer.csv"
                )
                saved = pd.read_csv(DATA / "saanjh-0.6" / previous)
                keys = ["city", "day"]
                cols = ["event", "order", "saanjh"]
                pd.testing.assert_frame_equal(
                    held.set_index(keys)[cols].sort_index(),
                    saved.set_index(keys)[cols].sort_index(),
                    atol=1e-9,
                    rtol=1e-9,
                )
            result = summary(held)
            print(
                variant,
                name,
                result["city_mean"],
                result["brier_change_ci"],
                flush=True,
            )
            save(OUT / f"{variant}-{name}.json", result)
            held.to_csv(OUT / f"{variant}-{name}.csv", index=False)
        # Fit the deployment-independent replay mapping only after evaluation.
        # These are expanding-time held-out predictions from v0.6, not in-sample fits.
        prefix = "temporal-" if variant == "temporal" else ""
        prev = pd.read_csv(DATA / "saanjh-0.6" / f"{prefix}future.csv")
        expected = rows.loc[rows.day.isin(sorted(rows.day.unique())[60:]), TARGETS]
        pd.testing.assert_frame_equal(
            prev[TARGETS].sort_values(TARGETS).reset_index(drop=True),
            expected.sort_values(TARGETS).reset_index(drop=True),
            check_dtype=False,
        )
        save(OUT / f"{variant}-mapping.json", calibrator(prev))


if __name__ == "__main__":
    run()
