"""Train independent image-only ranking models. Test only across held-out cameras."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostRanker
from images import OUT, annotations, describe, pixels
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

METHODS = ["warm", "sat", "bottom", "ridge", "rank"]
EXTRA_METHODS = ["vision", "laion", "nima"]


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


def predict(models, x, vectors=None):
    scores = {}
    for name, entry in models.items():
        if name == "vision":
            if vectors is None or len(vectors) != len(x):
                raise ValueError("Expected one CLIP vector per frame")
            scores[name] = entry.predict(vectors)
        else:
            cols, model = entry
            scores[name] = model.predict(x[cols])
    return scores


class ImageJudge:
    """Score JPEGs with the same preprocessing used for the camera pilot."""

    def __init__(self, references=False, standalone=False):
        from vision import Encoder

        path = OUT / "judge.joblib"
        self.bundle = joblib.load(path)
        self.digest = sha256(path.read_bytes()).hexdigest()
        self.method = "vision" if "vision" in self.bundle else "rank"
        self.standalone = None
        if standalone:
            from range_judge import PATH

            if not PATH.exists():
                raise ValueError("Train the photo scale with range_judge.py first")
            self.standalone = joblib.load(PATH)
        self.encoder = (
            Encoder() if self.method == "vision" or references or standalone else None
        )
        self.nima = None
        if references:
            from references import Nima

            self.nima = Nima()

    def score(self, images):
        rows = pd.DataFrame([describe(pixels(raw)) for raw in images])
        vectors = self.encoder.encode(images) if self.encoder else None
        scores = predict(self.bundle, rows, vectors)
        if self.standalone is not None:
            from range_judge import band, score, tails

            scores["scene"], scores["photo_rating"] = score(self.standalone, vectors)
            risks = tails(self.standalone["tails"], scores["scene"])
            scores["poor_estimate"], scores["exceptional_estimate"] = risks.T
            scores["band"] = [
                band(r, p, e)
                for r, (p, e) in zip(scores["photo_rating"], risks, strict=True)
            ]
            low, high = self.standalone["limits"]
            scores["extrapolated"] = (scores["scene"] < low) | (scores["scene"] > high)
        if self.nima:
            from references import laion_scores

            scores["laion"] = laion_scores(vectors)
            scores["nima"] = [self.nima.score(raw) for raw in images]
        return rows.assign(**scores)


def compare(group, gap, methods=METHODS):
    y = group.beauty.to_numpy()
    i, j = np.triu_indices(len(y), 1)
    keep = np.abs(y[i] - y[j]) > gap
    i, j = i[keep], j[keep]
    if not len(i):
        return 0, None
    diff = group[methods].to_numpy()
    sign = np.sign((diff[i] - diff[j]) * (y[i] - y[j])[:, None])
    return len(i), ((sign + 1) / 2).mean(0)


def evaluate(rows, gap=0):
    methods = METHODS + [name for name in EXTRA_METHODS if name in rows]
    scores = []
    count = 0
    for _, group in rows.groupby("camera"):
        n, r = compare(group, gap, methods)
        if n:
            count += n
            scores.append(r)
    if not scores:
        raise ValueError("No comparable pairs")
    rates = np.stack(scores)
    ids = np.random.default_rng(42).integers(len(rates), size=(2000, len(rates)))
    boot = rates[ids].mean(1)
    results = {"frames": len(rows), "cameras": len(rates), "pairs": count}
    for i, k in enumerate(methods):
        results[k] = [
            float(rates[:, i].mean()),
            *np.quantile(boot[:, i], [0.025, 0.975]).tolist(),
        ]
    for k in ["sat", "bottom", "ridge"]:
        delta = boot[:, methods.index("rank")] - boot[:, methods.index(k)]
        results["rank_minus_" + k] = np.quantile(delta, [0.025, 0.975]).tolist()
    if "vision" in methods:
        for k in ["rank", "sat", "bottom", "laion", "nima"]:
            if k not in methods:
                continue
            delta = boot[:, methods.index("vision")] - boot[:, methods.index(k)]
            results["vision_minus_" + k] = np.quantile(delta, [0.025, 0.975]).tolist()
    return results


def sensitivity(rows):
    """Check whether small camera groups or a single fold drive the result."""
    methods = [k for k in ["rank", *EXTRA_METHODS] if k in rows]
    records = []
    for (i, _), group in rows.groupby(["fold", "camera"]):
        n, rates = compare(group, 0, methods)
        if n:
            records.append(dict(fold=i, pairs=n, **dict(zip(methods, rates))))
    cameras = pd.DataFrame(records)

    def summarize(part, pooled=False):
        if part.empty:
            return None
        weights = part.pairs if pooled else None
        means = np.average(part[methods], axis=0, weights=weights)
        return dict(
            cameras=len(part), pairs=int(part.pairs.sum()), **dict(zip(methods, means))
        )

    return {
        "pair_weighted": summarize(cameras, pooled=True),
        "at_least_ten_pairs": summarize(cameras[cameras.pairs >= 10]),
        "by_fold": {str(i): summarize(part) for i, part in cameras.groupby("fold")},
    }


def run(use_vision=False, references=False):
    use_vision = use_vision or references
    rows = load_data()
    methods = METHODS.copy()
    if use_vision:
        from vision import embeddings, fit_ranker

        vectors = embeddings(rows.name)
        methods.append("vision")
    if references:
        from references import NIMA_CACHE, laion_scores

        nima = pd.read_csv(NIMA_CACHE, index_col="name").nima
        if not nima.index.is_unique or set(nima.index) != set(rows.name):
            raise ValueError("NIMA image cohort mismatch")
        if not nima.between(1, 10).all():
            raise ValueError("Expected a NIMA mean rating from 1 to 10")
        rows["nima"] = rows.name.map(nima)
        rows["laion"] = laion_scores(vectors)
        methods.extend(["laion", "nima"])
    for i in range(5):
        test = rows.fold == i
        if not test.any():
            raise ValueError("No cameras in fold")
        for name, scores in predict(fit(rows[~test]), rows[test]).items():
            rows.loc[test, name] = scores
        if use_vision:
            model = fit_ranker(rows[~test], vectors[~test])
            rows.loc[test, "vision"] = model.predict(vectors[test])
    if not np.isfinite(rows[methods]).all().all():
        raise ValueError("Missing prediction")
    strong = rows[rows.twilight > 0.8]
    result = {
        "all_scenes": evaluate(rows),
        "sunrise_sunset": evaluate(strong),
        "strong_contrast": evaluate(strong, 0.15),
        "twilight_sensitivity": sensitivity(strong),
        "folds": rows.groupby("fold").camera.nunique().tolist(),
    }
    rows[["name", "camera", "fold", "beauty", "twilight", *methods]].to_csv(
        OUT / "held-out.csv", index=False
    )
    (OUT / "metrics.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    models = fit(rows)
    if use_vision:
        models["vision"] = fit_ranker(rows, vectors)
    temporary = OUT / "judge.tmp"
    joblib.dump(models, temporary)
    temporary.replace(OUT / "judge.joblib")
    for k in ["all_scenes", "sunrise_sunset", "strong_contrast"]:
        print(k, result[k], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--score", type=Path, nargs="+", help="Score JPEGs using the fitted judge"
    )
    parser.add_argument(
        "--vision", action="store_true", help="Include cached CLIP features"
    )
    parser.add_argument(
        "--references",
        action="store_true",
        help="Compare CLIP judge to frozen LAION and NIMA",
    )
    parser.add_argument(
        "--range", action="store_true", help="Require a fitted standalone photo scale"
    )
    args = parser.parse_args()
    if args.range and not args.score:
        parser.error("Use --range with --score. Train with range_judge.py.")
    if args.score:
        from range_judge import PATH

        judge = ImageJudge(args.references, standalone=args.range or PATH.exists())
        if args.vision and judge.method != "vision":
            parser.error("Train the vision judge first")
        for path in args.score:
            row = judge.score([path.read_bytes()]).iloc[0]
            result = {
                "file": path.name,
                "method": judge.method,
                "relative_score": float(row[judge.method]),
            }
            if judge.standalone is not None:
                result.update(
                    photo_rating=float(row.photo_rating),
                    band=row.band,
                    poor_estimate=float(row.poor_estimate),
                    exceptional_estimate=float(row.exceptional_estimate),
                    extrapolated=bool(row.extrapolated),
                )
            if args.references:
                result.update(laion=float(row.laion), nima=float(row.nima))
            print(json.dumps(result, allow_nan=False))
    else:
        run(args.vision, args.references)
