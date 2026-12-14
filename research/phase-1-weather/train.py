"""Reproducible offline evaluations, separate for each weather source."""

import argparse
import json

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRanker
from features import LAYERS, OUT, dataset
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

METHODS = ["cloud", "local", "logistic", "gam", "point", "boost", "rank"]
PROBS = METHODS[1:-1]
TARGETS = ["city", "day", "good", "residual"]
INPUTS = [prefix + k for prefix in ("", "near_", "far_") for k in LAYERS] + [
    "bearing",
    "patchiness",
    "low_barrier",
    "contrast",
]


def inputs(data):
    columns = INPUTS + (["humidity", "rain"] if "humidity" in data else [])
    if set(data.columns) != set(columns + TARGETS) or not data.columns.is_unique:
        raise ValueError("Unexpected features or targets")
    x = data[columns]
    if not np.isfinite(x).all().all():
        raise ValueError("Missing or non-finite inputs")
    return x


def select(x, name):
    if name == "local":
        return x[LAYERS]
    if name == "point":
        return x[LAYERS + ["bearing"] + [k for k in ("humidity", "rain") if k in x]]
    return x


def fit(data):
    x = inputs(data)
    y = data.good
    base = {
        "iterations": 85,
        "depth": 4,
        "learning_rate": 0.06,
        "random_seed": 42,
        "thread_count": 2,
        "verbose": False,
        "allow_writing_files": False,
    }

    def logistic():
        return make_pipeline(StandardScaler(), LogisticRegression(alpha=1 / 0.15))

    return {
        "local": logistic().fit(select(x, "local"), y),
        "logistic": logistic().fit(x, y),
        "gam": make_pipeline(
            SplineTransformer(n_knots=4, degree=2), LogisticRegression(alpha=1 / 0.3)
        ).fit(x, y),
        "point": CatBoostClassifier(**base).fit(select(x, "point"), y),
        "boost": CatBoostClassifier(**base).fit(x, y),
        "rank": CatBoostRanker(loss_function="QueryRMSE", **base).fit(
            x, data.residual, group_id=data.city.to_numpy()
        ),
    }


def splits(data, protocol):
    dates = sorted(data.day.unique())
    if protocol == "future":
        for cut in range(60, len(dates), 30):
            yield (
                data[data.day < dates[cut]],
                data[data.day.isin(dates[cut : cut + 30])],
            )
    else:
        for city in sorted(data.city.unique()):
            yield data[data.city != city], data[data.city == city]


def predict(data, protocol):
    chunks = []
    for fold, (train, test) in enumerate(splits(data, protocol)):
        models = fit(train)
        x = inputs(test)
        out = test[TARGETS].copy()
        out["fold"] = fold
        out["cloud"] = 1 - x.total / 100
        for name in PROBS:
            out[name] = models[name].predict_proba(select(x, name))[:, 1]
        out["rank"] = models["rank"].predict(x)
        chunks.append(out)
    return pd.concat(chunks)


def metrics(g, name):
    y, score = g.good, g[name]
    k = len(g) * 0.15
    boundary = np.sort(score)[::-1][int(k)]
    above = score > boundary
    hits = y[above].sum() + (k - above.sum()) * y[score == boundary].mean()
    return {
        "auc": roc_auc_score(y, score) if y.nunique() == 2 else np.nan,
        "precision": hits / k,
        "recall": hits / y.sum() if y.sum() else np.nan,
        "brier": ((score - y) ** 2).mean() if name in PROBS else np.nan,
        "rho": g.residual.corr(score, method="spearman")
        if score.nunique() > 1
        else np.nan,
    }


def weighted_auc(s, pos, w, den):
    wins = (np.sign(s[pos, None] - s[None, ~pos]) + 1) / 2
    return ((w[:, pos] @ wins) * w[:, ~pos]).sum(1) / np.where(den, den, np.nan)


def uncertainty(pred):
    # Resample entire weeks jointly across cities. Count wins between
    # weighted positive and negative days within each held-out fold.
    week = (pd.to_datetime(pred.day) - pd.to_datetime(pred.day).min()).dt.days // 7
    n = week.max() + 1
    weights = np.random.default_rng(42).multinomial(n, np.ones(n) / n, 1000)
    samples = []
    for _, g in pred.groupby(["city", "fold"]):
        pos = g.good.values == 1
        if not pos.any() or pos.all():
            continue
        w = weights[:, week.loc[g.index]]
        den = w[:, pos].sum(1) * w[:, ~pos].sum(1)

        samples.append(
            np.stack(
                [weighted_auc(g[name].values, pos, w, den) for name in METHODS], axis=1
            )
        )
    # Match the point estimate by giving each city equal weight even
    # when some forward folds lack positive examples.
    cities = [
        c for (c, _), g in pred.groupby(["city", "fold"]) if g.good.nunique() == 2
    ]
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        a = np.nanmean(
            [
                np.nanmean([s for s, c in zip(samples, cities) if c == city], axis=0)
                for city in sorted(set(cities))
            ],
            axis=0,
        )
    return [
        np.nanpercentile(a - a[:, i : i + 1], [2.5, 97.5], axis=0).T
        for i in (0, 1, METHODS.index("point"))
    ]


def evaluate(pred):
    sky_ci, ci, point_ci = uncertainty(pred)
    result = []
    for i, name in enumerate(METHODS):
        groups = pd.DataFrame(
            [
                dict(city=c, **metrics(g, name))
                for (c, _), g in pred.groupby(["city", "fold"])
            ]
        )
        row = groups.groupby("city").mean().mean().to_dict()
        score = pred[name]
        bins = []
        if name in PROBS:
            for _, chunk in pred.groupby((score * 10).astype(int)):
                bins.append([len(chunk), chunk[name].mean(), chunk.good.mean()])
        result.append(
            dict(
                model=name,
                **row,
                lo=ci[i, 0],
                hi=ci[i, 1],
                sky_lo=sky_ci[i, 0],
                sky_hi=sky_ci[i, 1],
                point_lo=point_ci[i, 0],
                point_hi=point_ci[i, 1],
                eligible=int(groups.auc.count()),
                calibration=bins,
            )
        )
    return result


def read_predictions(path):
    # Preserve exact ties when checking scores after a CSV round trip.
    return pd.read_csv(path, converters={k: float for k in [*METHODS, "residual"]})


def run(source):
    dest = OUT / source
    dest.mkdir(parents=True, exist_ok=True)
    data = dataset(source)
    result = {}
    for protocol in ("future", "cities"):
        pred = predict(data, protocol)
        pred.to_csv(dest / f"{protocol}.csv", index=False)
        rows = evaluate(pred)
        print(protocol, len(pred), pred.good.sum(), flush=True)
        print(
            pd.DataFrame(rows)
            .drop(columns="calibration")
            .round(4)
            .to_string(index=False),
            flush=True,
        )
        result[protocol] = [
            {
                k: None if isinstance(v, float) and np.isnan(v) else v
                for k, v in row.items()
            }
            for row in rows
        ]
    models = fit(data)
    columns = list(inputs(data))
    joblib.dump(
        {"source": source, "features": columns, "models": models},
        dest / "models.joblib",
    )
    result["importance"] = dict(zip(columns, models["boost"].feature_importances_))
    print(sorted(result["importance"].items(), key=lambda x: -x[1])[:5])
    result["errors"] = {}
    for protocol in ("future", "cities"):
        p = read_predictions(dest / f"{protocol}.csv")
        result["errors"][protocol] = pd.concat(
            [p[p.good == 1].nsmallest(6, "boost"), p[p.good == 0].nlargest(6, "boost")]
        )[["city", "day", "good", "boost"]].values.tolist()
        result.setdefault("groups", {})[protocol] = [
            [
                c,
                g.day.min(),
                g.day.max(),
                len(g),
                int(g.good.sum()),
                *[
                    metrics(g, name)["auc"] if g.good.nunique() == 2 else None
                    for name in METHODS
                ],
            ]
            for (c, _), g in p.groupby(["city", "fold"])
        ]
    payload = json.dumps(result, default=float, indent=2, allow_nan=False)
    (dest / "metrics.json").write_text(payload, encoding="utf8")
    from report import render

    render()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=["era", "gfs"])
    run(parser.parse_args().source)
