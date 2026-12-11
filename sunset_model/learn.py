"""Fit a small logistic correction to the colour index with rated Indian evenings."""
import math
from statistics import mean
from sky import VERSION

FEATURES = ("low", "mid", "high", "gap", "rain", "moist", "haze", "no_aod",
            "glow", "clear", "spread", "single", "season_sin", "season_cos", "lead")


def prior(f):
    # Provisional link for training. The displayed baseline is always a relative index.
    return 4 * (f["base"] - .5)


def sigmoid(z):
    return 1 / (1 + math.exp(-max(-40, min(40, z))))


def corrected(f, model):
    if model["version"] != VERSION or set(model["weights"]) != set(FEATURES):
        raise ValueError("Incompatible learned weights")
    return sigmoid(prior(f) + model["intercept"] + sum(
        w*(f[k]-model["center"][k]) for k, w in model["weights"].items()))


def fit(rows):
    if len({r["y"] for r in rows}) < 2:
        raise ValueError("Need both worthwhile and ordinary evenings in the training split")
    centers = {k: mean(r["f"][k] for r in rows) for k in FEATURES}
    X = [(prior(r["f"]), [1.] + [r["f"][k]-centers[k] for k in FEATURES], r["y"])
         for r in rows]
    weights = [0.]*(len(FEATURES)+1)
    # Minimise summed binary cross entropy plus an L2 penalty on the corrections.
    ridge = 3.
    rate = 1 / (.25*sum(sum(x*x for x in xs) for _,xs,_ in X) + ridge)
    for step in range(500):
        grad = [ridge*w for w in weights]
        for offset, xs, y in X:
            residual = sigmoid(offset + sum(a*b for a,b in zip(weights, xs))) - y
            for i,x in enumerate(xs):
                grad[i] += residual*x
        weights = [w-rate*g for w,g in zip(weights, grad)]
        if rate*max(map(abs, grad)) < 1e-6:
            break
    return dict(version=VERSION, events=len(rows), center=centers,
                intercept=weights[0], weights=dict(zip(FEATURES, weights[1:])),
                target="majority of 4-5 ratings", last_day=max(r["day"] for r in rows))


def split(rows, holdout=None):
    # Keep entire evenings together. New-city test also excludes later dates from training.
    days = sorted({r["day"] for r in rows})
    if len(days) < 2:
        raise ValueError("Need ratings from multiple dates")
    cutoff = days[int(.8*len(days))]
    train = [r for r in rows if r["day"] < cutoff and r["site"] != holdout]
    test = [r for r in rows if r["day"] >= cutoff and (not holdout or r["site"] == holdout)]
    if not test:
        raise ValueError("No ratings for the requested holdout in the latest dates")
    return train, test, cutoff


def evaluate(rows, predict):
    # Compare at an equal outing budget. Give boundary ties proportional credit.
    pairs = [(predict(r["f"]), r["y"]) for r in rows]
    k = math.ceil(len(rows)/3)
    threshold = sorted((p for p,y in pairs), reverse=True)[k-1]
    above = [y for p,y in pairs if p > threshold]
    tied = [y for p,y in pairs if p == threshold]
    hits = sum(above) + (k-len(above))*mean(tied)
    positive = sum(y for p,y in pairs)
    return dict(brier=round(mean((p-y)**2 for p,y in pairs), 5),
                outings=k, worthwhile=positive,
                recall=round(hits/positive, 4) if positive else None,
                precision=round(hits/k, 4))


def overhead_only(f):
    # Comparable baseline using only local cloud layers. No haze, rain or distant clouds.
    canvas = 1 - (1 - f["high"]) * (1 - .8*f["mid"])
    index = (1-.77*f["low"])*max(.20+.80*math.sqrt(canvas), .60-.18*canvas)
    return sigmoid(4*(index-.5))


def compare(rows, holdout=None):
    train, test, cutoff = split(rows, holdout)
    model = fit(train)
    return dict(train=len(train), test=len(test), test_from=cutoff, unseen_site=holdout,
                overhead_only=evaluate(test, overhead_only),
                without_path=evaluate(test, lambda f: sigmoid(4*(f["no_path"]-.5))),
                prior=evaluate(test, lambda f: sigmoid(prior(f))),
                candidate=evaluate(test, lambda f: corrected(f, model)))
