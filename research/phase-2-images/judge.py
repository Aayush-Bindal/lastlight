"""Train independent image-only ranking models. Test only across held-out cameras."""

import json
from hashlib import sha256

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostRanker
from images import OUT, annotations, describe, pixels
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

METHODS = ["warm", "sat", "bottom", "ridge", "rank"]


def fold(camera):
    return int(sha256(camera.encode()).hexdigest(), 16) % 5


def load_data():
    labels = annotations()
    rows = pd.read_json(OUT / "features.jsonl", lines=True, dtype=False)
    if rows.name.duplicated().any() or rows.fingerprint.duplicated().any():
        raise ValueError("Duplicate source frame")
    rows["camera"] = rows.name.str.split("/").str[0]
    rows["beauty"] = [labels[n]["beautiful"] for n in rows.name]
    rows["twilight"] = [labels[n].get("sunrisesunset", np.nan) for n in rows.name]
    rows["fold"] = rows.camera.map(fold)
    return rows.sort_values(["camera", "name"]).reset_index(drop=True)


def fit(train):
    top = [k for k in describe(np.zeros((96, 128, 3))) if not k.startswith("bottom_")]

    def linear(cols):
        # Remove camera-specific means from training examples only.
        x = train[cols]
        centered = x - x.groupby(train.camera).transform("mean")
        y = train.beauty - train.groupby("camera").beauty.transform("mean")
        return make_pipeline(StandardScaler(), Ridge(alpha=100)).fit(centered, y)

    bottom = ["bottom_" + k for k in top]

    def rank(cols):
        model = CatBoostRanker(
            loss_function="QueryRMSE",
            iterations=125,
            learning_rate=0.07,
            depth=5,
            thread_count=2,
            random_seed=42,
            verbose=False,
            allow_writing_files=False,
        )
        return model.fit(train[cols], train.beauty, group_id=train.camera.to_numpy())

    return {
        "rank": (top, rank(top)),
        "ridge": (top, linear(top)),
        "bottom": (bottom, rank(bottom)),
    }


def predict(models, x):
    return {k: model.predict(x[cols]) for k, (cols, model) in models.items()}


def compare(group, gap):
    y = group.beauty.to_numpy()
    i, j = np.triu_indices(len(y), 1)
    keep = np.abs(y[i] - y[j]) > gap
    i, j = i[keep], j[keep]
    if not len(i):
        return 0, None
    diff = group[METHODS].to_numpy()
    sign = np.sign((diff[i] - diff[j]) * (y[i] - y[j])[:, None])
    return len(i), ((sign + 1) / 2).mean(0)


def evaluate(rows, gap=0):
    scores = []
    count = 0
    for _, group in rows.groupby("camera"):
        n, r = compare(group, gap)
        if n:
            count += n
            scores.append(r)
    if not scores:
        raise ValueError("No comparable pairs")
    rates = np.stack(scores)
    ids = np.random.default_rng(42).integers(len(rates), size=(2000, len(rates)))
    boot = rates[ids].mean(1)
    results = {"frames": len(rows), "cameras": len(rates), "pairs": count}
    for i, k in enumerate(METHODS):
        results[k] = [
            float(rates[:, i].mean()),
            *np.quantile(boot[:, i], [0.025, 0.975]).tolist(),
        ]
    for k in ["sat", "bottom", "ridge"]:
        delta = boot[:, METHODS.index("rank")] - boot[:, METHODS.index(k)]
        results["rank_minus_" + k] = np.quantile(delta, [0.025, 0.975]).tolist()
    return results


def run():
    rows = load_data()
    for i in range(5):
        test = rows.fold == i
        if not test.any():
            raise ValueError("No cameras in fold")
        for name, scores in predict(fit(rows[~test]), rows[test]).items():
            rows.loc[test, name] = scores
    if not np.isfinite(rows[METHODS]).all().all():
        raise ValueError("Missing prediction")
    strong = rows[rows.twilight > 0.8]
    result = {
        "all_scenes": evaluate(rows),
        "sunrise_sunset": evaluate(strong),
        "strong_contrast": evaluate(strong, 0.15),
        "folds": rows.groupby("fold").camera.nunique().tolist(),
    }
    rows[["name", "camera", "fold", "beauty", "twilight", *METHODS]].to_csv(
        OUT / "held-out.csv", index=False
    )
    (OUT / "metrics.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    joblib.dump(fit(rows), OUT / "judge.joblib")
    for k in ["all_scenes", "sunrise_sunset", "strong_contrast"]:
        print(k, result[k], flush=True)


if __name__ == "__main__":
    run()
