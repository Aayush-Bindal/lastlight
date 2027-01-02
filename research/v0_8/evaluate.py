"""Score the fixed camera cohorts, without modifying any fitted parameters."""

import argparse

import numpy as np
import pandas as pd

from research.burnaby import report
from research.sky_study.common import save
from research.v0_7 import transfer
from research.v0_7.camera_model import compare, verified
from research.v0_7.fetch import OUT as PREVIOUS
from research.v0_7.outcomes import VIEWS, center
from research.v0_7.winter import intervals

from . import OUT
from .freeze import ANGLES, LOCK

WEST_SHA = "8d39159b16459f8092b419fad0dea68f280f95a813061847ea8c2ad4252c69f1"
SUNSET_SHA = "540430ec6ed5328380a5aee20c95b4c3b1d08286330f2c18bee001cb7e70bcb7"


def panel(df, target, methods):
    metrics = []
    for site, g in df.groupby("site"):
        y = g[target].to_numpy()
        if len(g) < 20 or len(set(y)) < 5:
            continue
        count = round(len(g) * 0.15)
        top = transfer.top(y, count)
        for key in methods:
            values = g[key].to_numpy()
            metrics.append(
                {
                    "site": site,
                    "method": key,
                    "n": len(g),
                    "agreement": compare(y, values)["agreement"],
                    "precision": float(top @ transfer.top(values, count) / count)
                    if target == "shift"
                    else None,
                }
            )
    by_site = pd.DataFrame(metrics)
    by_site.to_csv(OUT / (target + "-by-site.csv"), index=False)
    summary = by_site.groupby("method").agreement.mean().to_dict()
    result = {"days": len(df), "sites": by_site.site.nunique(), "agreement": summary}
    if target == "shift":
        result["precision"] = by_site.groupby("method").precision.mean().to_dict()
    return result


def western(bundle):
    old = pd.DataFrame(
        verified(PREVIOUS / "transfer-frozen.json", WEST_SHA)["forecasts"]
    )
    new = pd.DataFrame(bundle["west"])
    keys = transfer.KEYS
    for frame in (old, new):
        if list(zip(frame.site, frame.day)) != [(s, str(d)) for s, d in keys]:
            raise ValueError("Different western panel")
    frame = new.merge(old, on=["site", "day"], validate="1:1")
    frame["shift"], frame["peak"] = zip(
        *(transfer.observed(VIEWS[s], center(s, d)) for s, d in keys), strict=True
    )
    df = frame.dropna(subset=["shift", "peak"]).copy()
    if len(df) != 644 or df.site.nunique() != 7:
        raise ValueError("Unexpected camera coverage")
    methods = [*transfer.METHODS, "v08", "local08"]
    result = {}
    rotations = ["v08", *[f"rot{a}" for a in ANGLES[1:]]]
    # Require identical views for every offset before comparing directions.
    full = df.dropna(subset=rotations)
    for target in ("shift", "peak"):
        stats = panel(df, target, methods)
        matched = df.rename(
            columns={"change": "previous", "v08": "change", target: "target"}
        )
        stats["difference_intervals"] = intervals(
            matched, ("previous", "temporal", "local08")
        )
        orientation = {}
        for site, g in full.groupby("site"):
            if len(g) >= 20 and g[target].nunique() >= 5:
                orientation[site] = [
                    compare(g[target], g[k])["agreement"] for k in rotations
                ]
        if orientation:
            stats["direction"] = {
                "sites": len(orientation),
                "n": int(full.site.isin(orientation).sum()),
                "angles": ANGLES,
                "agreement": np.mean(list(orientation.values()), axis=0).tolist(),
            }
        result[target] = stats
        print(
            target,
            {k: round(100 * v, 2) for k, v in stats["agreement"].items()},
            flush=True,
        )
    return result


def burnaby(bundle):
    df, images = report.joined(SUNSET_SHA)
    extra = pd.DataFrame(bundle["burnaby"])
    report.validate(extra)
    df = df.merge(extra, on="day", validate="1:1")
    df.to_csv(OUT / "burnaby.csv", index=False)
    records = []
    for scope, g in [("all", df), ("stable", df[df.setup == "cm4-window-4"])]:
        for method in [*report.KEYS, "v08", "local08", "v08_mean"]:
            part = g.dropna(subset=[method])
            score = part[method]
            obs = part.reference
            records.append(
                {
                    "period": scope,
                    "method": method,
                    "days": len(part),
                    **compare(obs, score),
                    "colour_vs_grey": compare(
                        (part.colour != "grey").astype(int), score
                    )["agreement"],
                    "warm_agreement": compare(part.warm_percent, score)["agreement"],
                }
            )
    stats = pd.DataFrame(records)
    stats.to_csv(OUT / "burnaby-metrics.csv", index=False)
    report.gallery(
        OUT / "gallery.html",
        df,
        images,
        stats,
        {
            "v0.8 research": "v08 v05 snapshot_adjusted temporal_adjusted v07_change v08_mean local08",
            **report.GROUPS,
        },
    )
    # Compare calls at both existing cutoffs for the versions with a 0–100 scale.
    decisions = []
    for method in [
        "legacy",
        "v02",
        "v03",
        "v04",
        "v05",
        "snapshot_adjusted",
        "single_adjusted",
        "temporal_adjusted",
        "v07_original",
        "v07_change",
        "v08",
        "v08_mean",
        "local08",
    ]:
        for cutoff in (36, 65):
            flag = df[method] >= cutoff
            decisions.append(
                {
                    "method": method,
                    "threshold": cutoff,
                    "grey_flagged": int((flag & (df.colour == "grey")).sum()),
                    "colourful_missed": int((~flag & (df.colour == "colourful")).sum()),
                    "some_colour_missed": int(
                        (~flag & (df.colour == "some colour")).sum()
                    ),
                }
            )
    pd.DataFrame(decisions).to_csv(OUT / "burnaby-decisions.csv", index=False)
    print(
        stats[stats.method.isin(["v08", "local08", "v08_mean"])]
        .round(4)
        .to_string(index=False),
        flush=True,
    )


def evaluate(digest):
    frozen = verified(LOCK, digest)
    burnaby(frozen)
    results = western(frozen)
    save(OUT / "results.json", {"frozen": digest, **results})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluate", required=True)
    evaluate(parser.parse_args().evaluate)
