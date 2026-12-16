"""Train from zero in every split. Report the final all-data bundle separately."""

import json
import warnings

import joblib
import numpy as np
import pandas as pd
from archive_rows import OUT, ROOT, load
from model import features, fit, predict
from train import metrics, read_predictions, splits, weighted_auc

METHODS = ["v05", "boost", "rank", "event", "order", "saanjh"]
KEYS = ["city", "day", "fold"]


def evaluate_folds(data, x, protocol):
    parts = []
    for fold, (train, test) in enumerate(splits(data, protocol)):
        model = fit(x.loc[train.index], train)
        scores = predict(model, x.loc[test.index])
        parts.append(test.assign(fold=fold).join(scores))
        print(protocol, fold, len(train), len(test), flush=True)
    held = pd.concat(parts).reset_index(drop=True)
    # Join previous held-out predictions only after predicting every row.
    ref = read_predictions(ROOT / "weather-study" / "gfs" / f"{protocol}.csv")
    if len(ref) != len(held):
        raise ValueError("Different Phase 1 evaluation cohort")
    merged = held.merge(
        ref[KEYS + ["good", "residual", "boost", "rank"]],
        on=KEYS,
        validate="one_to_one",
        how="left",
        suffixes=("", "_ref"),
    )
    for name in ["residual", "good"]:
        if not np.allclose(merged[name], merged.pop(name + "_ref"), rtol=0, atol=1e-12):
            raise ValueError("Changed Stanford targets or split")
    return merged


def intervals(held, methods=METHODS):
    # Shared seven-day block weights, with equal city weighting as in Phase 1.
    dates = pd.to_datetime(held.day)
    weeks = (dates - dates.min()).dt.days // 7
    n = int(weeks.max() + 1)
    weights = np.random.default_rng(42).multinomial(n, np.ones(n) / n, 1000)
    cities = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for _, city in held.groupby("city"):
            values = []
            for _, g in city.groupby("fold"):
                pos = g.good.to_numpy() == 1
                if pos.all() or not pos.any():
                    continue
                w = weights[:, weeks.loc[g.index]]
                den = w[:, pos].sum(1) * w[:, ~pos].sum(1)
                values.append(
                    np.stack(
                        [weighted_auc(g[k].to_numpy(), pos, w, den) for k in methods],
                        axis=1,
                    )
                )
            if values:
                cities.append(np.nanmean(values, axis=0))
        draws = np.nanmean(cities, axis=0)
    return {
        k: np.nanquantile(
            draws[:, methods.index("saanjh")] - draws[:, i], [0.025, 0.975]
        ).tolist()
        for i, k in enumerate(methods)
        if k != "saanjh"
    }


def report(held):
    groups = held.groupby(["city", "fold"])
    scores = {}
    for k in METHODS:
        by_city = (
            pd.DataFrame([{"city": city, **metrics(g, k)} for (city, _), g in groups])
            .groupby("city")
            .mean()
        )
        scores[k] = by_city.drop(columns="brier").mean().to_dict()
        if k in ("event", "boost"):
            scores[k]["brier"] = float(
                ((held[k] - held.good) ** 2)
                .groupby([held.city, held.fold])
                .mean()
                .groupby(level=0)
                .mean()
                .mean()
            )
        scores[k]["city_auc"] = by_city.auc.to_dict()
        print(
            k,
            *(f"{m}={v:.4f}" for m, v in scores[k].items() if m != "city_auc"),
            flush=True,
        )
    return {
        "rows": len(held),
        "positives": int(held.good.sum()),
        "methods": scores,
        "auc_differences": intervals(held),
    }


def save_model(x, data, name):
    final = fit(x, data)
    final["through"] = data.day.max()
    final["rows"] = len(data)
    path = OUT / name
    tmp = path.with_suffix(".tmp")
    joblib.dump(final, tmp)
    tmp.replace(path)


def run():
    data, clouds = load()
    x = features(clouds)
    result = {}
    for protocol in ("future", "cities"):
        held = evaluate_folds(data, x, protocol)
        held.to_csv(OUT / f"{protocol}.csv", index=False)
        result[protocol] = report(held)
        print(result[protocol]["auc_differences"], flush=True)
    save_model(x, data, "weather.joblib")
    (OUT / "metrics.json").write_text(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    run()
