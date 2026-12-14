"""Rank standalone photos relative to Brown twilight scenes, keeping cameras disjoint."""

import json
from itertools import combinations

import numpy as np
from images import OUT
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.metrics import average_precision_score, roc_auc_score
from vision import ENCODER_SHA, fit_ranker

PATH = OUT / "range.joblib"
BANDS = ("very poor", "muted", "ordinary", "beautiful", "exceptional")
TAIL_THRESHOLD = 1 / 3


def band(rating, poor, exceptional):
    """A missed extreme costs twice a false flag in this screening rule."""
    if rating < 40:
        return BANDS[0] if poor >= TAIL_THRESHOLD else BANDS[1]
    if rating >= 60:
        return BANDS[4] if exceptional >= TAIL_THRESHOLD else BANDS[3]
    return BANDS[2]


def fit_heads(rows, features):
    """Keep an absolute scene estimate and a camera-relative estimate."""
    w = 1 + 6 * rows.twilight.fillna(0).to_numpy() ** 2
    w /= w.mean()
    camera = fit_ranker(rows, features)
    scene = Ridge(alpha=3).fit(features, rows.beauty.to_numpy(), sample_weight=w)
    # The camera model has no intercept. Anchor it on training images only.
    offset = np.average(rows.beauty.to_numpy() - camera.predict(features), weights=w)
    return scene, camera, float(offset)


def raw_scores(heads, features):
    scene, camera, offset = heads
    relative = camera.predict(features)
    combined = (2 * scene.predict(features) + relative + offset) / 3
    return np.column_stack((relative, combined))


def calibrate(raw, target):
    """Monotone logistic curve for fractional Brown beauty ratings."""
    x, y = np.asarray(raw), np.asarray(target)
    if x.ndim != 1 or x.shape != y.shape or not np.isfinite([x, y]).all() or len(x) < 2:
        raise ValueError("Expected matching finite scores and ratings")
    if x.std() == 0 or (y < 0).any() or (y > 1).any():
        raise ValueError("Expected varying scores and ratings in [0, 1]")
    z = (x - x.mean()) / x.std()

    def objective(params):
        a, b = params
        logits = a * z + b
        loss = np.sum(np.logaddexp(0, logits) - y * logits) + 0.5 * a**2
        error = expit(logits) - y
        return loss, np.array([error @ z + a, error.sum()])

    fit = minimize(objective, [1.0, 0.0], jac=True, bounds=[(0, None), (-12, 12)])
    if not fit.success:
        raise ValueError(fit.message)
    slope = fit.x[0] / x.std()
    return slope, fit.x[1] - slope * x.mean()


def rating(curve, raw):
    a, b = curve
    return 100 * expit(a * raw + b)


def fit_tails(raw, truth):
    return calibrate(-raw, truth <= 0.2), calibrate(raw, truth >= 0.8)


def tails(curves, raw):
    return np.column_stack((rating(curves[0], -raw), rating(curves[1], raw))) / 100


def score(bundle, features):
    if bundle["encoder"] != ENCODER_SHA:
        raise ValueError("Different image encoder. Refit the range judge.")
    raw = raw_scores(bundle["heads"], features)[:, 1]
    return raw, rating(bundle["curve"], raw)


def train(rows, vectors):
    """Fit each calibration curve inside its outer training set."""
    folds = rows.fold.to_numpy()
    ids = sorted(np.unique(folds))
    if len(ids) < 3 or rows.groupby("camera").fold.nunique().max() != 1:
        raise ValueError("Expected at least three disjoint camera folds")
    twilight = (rows.twilight > 0.8).to_numpy()
    x = vectors.astype(float, copy=False)
    # Excluding folds A and B gives both A's inner predictions for B and vice versa.
    inner = {i: np.full((len(rows), 2), np.nan) for i in ids}
    for a, b in combinations(ids, 2):
        fit = (folds != a) & (folds != b)
        heads = fit_heads(rows[fit], x[fit])
        for outer, held in ((a, b), (b, a)):
            test = (folds == held) & twilight
            inner[outer][test] = raw_scores(heads, x[test])
    raw = np.empty((len(rows), 2))
    scaled = np.empty_like(raw)
    risks = np.full_like(raw, np.nan)
    for i in ids:
        test = folds == i
        raw[test] = raw_scores(fit_heads(rows[~test], x[~test]), x[test])
        ref = ~test & twilight
        for k in range(2):
            curve = calibrate(inner[i][ref, k], rows.beauty.to_numpy()[ref])
            scaled[test, k] = rating(curve, raw[test, k])
        curves = fit_tails(inner[i][ref, 1], rows.beauty.to_numpy()[ref])
        risks[test] = tails(curves, raw[test, 1])
    held = rows.loc[twilight, ["name", "camera", "fold", "beauty"]].copy()
    held[["vision", "scene"]] = raw[twilight]
    held[["vision_rating", "scene_rating"]] = scaled[twilight]
    held[["poor_estimate", "exceptional_estimate"]] = risks[twilight]
    bundle = {
        "encoder": ENCODER_SHA,
        "heads": fit_heads(rows, x),
        "curve": calibrate(held.scene, held.beauty),
        "tails": fit_tails(held.scene, held.beauty),
        "limits": (held.scene.min(), held.scene.max()),
    }
    return held, bundle


def evaluate(held):
    """Compare the two calibrated scores on the same withheld photographs."""
    truth = held.beauty.to_numpy()
    poor, exceptional = truth <= 0.2, truth >= 0.8
    result = {
        "frames": len(held),
        "cameras": int(held.camera.nunique()),
        "poor": int(poor.sum()),
        "exceptional": int(exceptional.sum()),
    }
    errors = []
    for method in ("vision_rating", "scene_rating"):
        pred = held[method].to_numpy()
        errors.append(np.abs(pred - truth * 100))
        result[method] = {
            "mae": float(errors[-1].mean()),
            "spearman": float(spearmanr(pred, truth).statistic),
            "poor_auc": float(roc_auc_score(poor, -pred)),
            "exceptional_auc": float(roc_auc_score(exceptional, pred)),
            "poor_average_precision": float(average_precision_score(poor, -pred)),
            "exceptional_average_precision": float(
                average_precision_score(exceptional, pred)
            ),
        }
    # Bootstrap the change in photo-weighted MAE by whole cameras.
    ids = np.unique(held.camera, return_inverse=True)[1]
    delta = np.bincount(ids, weights=errors[1] - errors[0])
    draws = np.random.default_rng(42).integers(len(delta), size=(2000, len(delta)))
    diffs = delta[draws].sum(1) / np.bincount(ids)[draws].sum(1)
    result["mae_change_interval"] = np.quantile(diffs, [0.025, 0.975]).tolist()
    labels = [
        band(r, p, e)
        for r, p, e in zip(
            held.scene_rating,
            held.poor_estimate,
            held.exceptional_estimate,
            strict=True,
        )
    ]
    groups = held.groupby(labels)
    result["bands"] = {
        label: {
            "count": len(group),
            "human_mean": float(group.beauty.mean() * 100),
            "predicted_mean": float(group.scene_rating.mean()),
            "poor": int((group.beauty <= 0.2).sum()),
            "exceptional": int((group.beauty >= 0.8).sum()),
        }
        for label, group in groups
    }
    return result


def main():
    import joblib
    from judge import load_data
    from vision import embeddings

    rows = load_data()
    held, bundle = train(rows, embeddings(rows.name))
    report = json.dumps(evaluate(held), indent=2, allow_nan=False)
    (OUT / "range-metrics.json").write_text(report)
    held.to_csv(OUT / "range-held-out.csv", index=False)
    tmp = PATH.with_suffix(".tmp")
    joblib.dump(bundle, tmp)
    tmp.replace(PATH)
    print(report)


if __name__ == "__main__":
    main()
