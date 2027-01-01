"""Compare fixed weather forecasts on cameras and dates outside the ridge fits."""

import argparse
from hashlib import sha256
from statistics import mean
from time import monotonic

import numpy as np
import pandas as pd

from research.sky_study.cameras import PACIFIC
from research.sky_study.common import save
from sunset_model.sky import sunset

from . import camera_model as camera
from . import east
from .fetch import CUTOFF, EAST, OUT, SEASON, WEST
from .fields import windows
from .outcomes import LOCATIONS, TRAIN, VIEWS, series, shift, strength
from .winter import LOCK, intervals

MODEL_SHA = "179bb222c78f42964593fda403c7193fa3ae1b9f54af09c0326d73224de9e0f2"
SITES = tuple(s for s in VIEWS if s not in TRAIN)
KEYS = [(s, d) for d in SEASON if d >= CUTOFF for s in SITES]
METHODS = [
    "open",
    "low_gap",
    "v05_reduced",
    "single",
    "temporal",
    "v07",
    "change_weather",
    "change",
    "local_only",
]


def cohort(airports):
    if airports:
        views = {s: (cam,) for s, (cam, _, _) in east.AIRFIELDS.items()}
        return "east", east.KEYS, views, east.POINTS, EAST
    return "transfer", KEYS, VIEWS, LOCATIONS, WEST


def score(blocks):
    # Same import path as calibrate.py. The 0.5 comparator lacks humidity, aerosol
    # observations and vertical profiles. Do not equate it to a live prediction.
    from archive_rows import baseline

    change = camera.verified(LOCK, MODEL_SHA)
    original = camera.verified(camera.FREEZE, change["parent"])
    first, second, hours = map(np.array, zip(*blocks, strict=True))
    chosen = np.where((hours < 12)[:, None, None], first, second)

    def features(a, b, snap):
        return camera.design(
            camera.v6.features(snap),
            camera.v6.temporal.temporal_features(a, b, hours),
        )

    x = features(first, second, chosen)
    ref = camera.predict(original["models"], x)
    new = camera.predict(change["models"], x)
    # Intervention: replace every sunward sample with the viewer's cloud layers.
    # No refitting. This measures sensitivity to spatial information.
    flat = features(*(np.repeat(a[:, :1], 16, axis=1) for a in (first, second, chosen)))
    return ref.assign(
        low_gap=1 - x.low,
        v05_reduced=[baseline(row) for row in chosen],
        change_weather=new.weather,
        change=new.v07,
        local_only=camera.predict(change["models"], flat).v07,
    )[METHODS]


def freeze(airports):
    name, keys, _, points, region = cohort(airports)
    locked = OUT / (name + "-frozen.json")
    df = score([windows(points[s], d, region=region) for s, d in keys])
    df = df.assign(site=[s for s, _ in keys], day=[str(d) for _, d in keys])
    save(locked, {"models": MODEL_SHA, "forecasts": df.to_dict("records")})
    digest = sha256(locked.read_bytes()).hexdigest()
    print(len(df), "forecasts", digest, flush=True)
    return digest


def observed(cameras, t):
    points = [series(c) for c in cameras]
    shifts = [shift(p, t) for p in points]
    peaks = [strength(p, t) for p in points]

    def complete(values):
        return mean(values) if None not in values else None

    return complete(shifts), complete(peaks)


def top(values, k):
    """Fractional ties so equal forecasts cannot win by file or observation order."""
    a = np.asarray(values)
    if not 0 < k < len(a) or not np.isfinite(a).all():
        raise ValueError("Invalid selection")
    cut = np.partition(a, -k)[-k]
    return (a > cut) + (a == cut) * ((k - (a > cut).sum()) / (a == cut).sum())


def by_site(group, warm):
    y = group.target.to_numpy()
    k = max(1, round(len(y) * 0.15))
    best = top(y, k)
    metrics = {}
    for method in METHODS:
        prediction = group[method].to_numpy()
        metrics[method] = {"agreement": camera.compare(y, prediction)["agreement"]}
        # A warm camera can have a large point mass at zero. Avoid awarding
        # "hits" for selecting those evenings to fill a top-15% quota.
        if not warm:
            metrics[method]["precision"] = float(best @ top(prediction, k) / k)
    return {"n": len(y), "zero": int((y == 0).sum()), "metrics": metrics}


def summarize(df, target):
    frame = df.dropna(subset=[target]).rename(columns={target: "target"})
    sites, skipped = {}, {}
    for site in df.site.unique():
        g = frame[frame.site == site]
        if len(g) < 20 or g.target.nunique() < 5:
            skipped[site] = len(g)
        else:
            sites[site] = by_site(g, target == "peak")
    frame = frame[frame.site.isin(sites)]
    if not sites:
        return {"n": 0, "skipped": skipped, "mean": {}, "intervals": None}
    avg = {
        m: {
            k: mean(r["metrics"][m][k] for r in sites.values())
            for k in (["agreement"] if target == "peak" else ["agreement", "precision"])
        }
        for m in METHODS
    }
    ci = intervals(
        frame, ("temporal", "single", "open", "change_weather", "local_only")
    )
    return {
        "sites": sites,
        "skipped": skipped,
        "mean": avg,
        "intervals": ci,
        "n": len(frame),
    }


def overlap(df):
    """How often does a large shift co-occur with any positive red excess?"""
    matched = df.dropna(subset=["shift", "peak"])

    def row(g):
        best = top(g["shift"], round(0.15 * len(g)))
        positive = (g.peak > 0).to_numpy()
        return {
            "n": len(g),
            "any_warm": float(positive.mean()),
            "any_warm_in_top_shift": float(best @ positive / best.sum()),
        }

    return {site: row(g) for site, g in matched.groupby("site") if len(g) >= 20}


def evaluate(digest, airports):
    name, keys, views, points, _ = cohort(airports)
    data = camera.verified(OUT / (name + "-frozen.json"), digest)
    df = pd.DataFrame(data["forecasts"])
    if data["models"] != MODEL_SHA or list(zip(df.site, df.day)) != [
        (s, str(d)) for s, d in keys
    ]:
        raise ValueError("Unexpected forecasts")
    camera.matrix(df, METHODS)

    def center(s, d):
        return (
            sunset(d, *points[s])[0].astimezone(PACIFIC).replace(tzinfo=None, second=0)
        )

    df["shift"], df["peak"] = zip(
        *(observed(views[s], center(s, d)) for s, d in keys), strict=True
    )
    results = {"digest": digest, "scheduled": len(df), "overlap": overlap(df)}
    common = df.dropna(subset=["shift", "peak"])
    results["common"] = {}
    for target in ("shift", "peak"):
        results[target] = summarize(df, target)
        results["common"][target] = summarize(common, target)
        print(
            target,
            results[target]["n"],
            results[target]["mean"],
            results[target]["intervals"],
        )
    save(OUT / (name + ".json"), results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--east", action="store_true")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--freeze", action="store_true")
    action.add_argument("--evaluate", metavar="DIGEST")
    action.add_argument(
        "--overnight",
        action="store_true",
        help="Resume eastern grids for up to four hours, freeze, then evaluate",
    )
    args = parser.parse_args()
    if args.overnight:
        if not args.east:
            parser.error("--overnight requires --east")
        east.fetch(deadline=monotonic() + 4 * 3600)
        evaluate(freeze(True), True)
    elif args.freeze:
        freeze(args.east)
    else:
        evaluate(args.evaluate, args.east)
