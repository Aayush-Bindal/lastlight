"""Compare sealed forecasts with image-only rankings. Neither side is ground truth."""

import argparse
import json
import sys
from datetime import datetime, timedelta
from hashlib import sha256

import numpy as np
import pandas as pd
from cameras import OFFSETS, OUT, PROJECT, SITES, events, save

sys.path.insert(0, str(PROJECT / "research/phase-2-images"))
from judge import ImageJudge

FORECAST_SHA = "482318b1be22f88a53298d4d83aee3df4b0ea20cf0f40af24762b6669430e252"
PREDICTORS = ("local", "toward", "away", "rank")
SCOUT = "2016-05-18"


def sequences():
    seen = set()
    for site, day, target, _ in events():
        folder = OUT / site / str(day)
        frames = json.loads((folder / "frames.json").read_text())
        images = []
        for frame in frames:
            if frame["offset"] not in OFFSETS:
                raise ValueError("Unexpected frame")
            aim = target + timedelta(minutes=frame["offset"])
            if abs((datetime.fromisoformat(frame["utc"]) - aim).total_seconds()) > 450:
                raise ValueError("Outside time window")
            raw = (folder / (frame["id"] + ".jpg")).read_bytes()
            digest = sha256(raw).hexdigest()
            if digest != frame["sha256"]:
                raise ValueError("Camera image changed")
            if digest not in seen:
                images.append(raw)
                seen.add(digest)
        ok = len(images) == 3 and [f["offset"] for f in frames] == list(OFFSETS)
        yield site, str(day), images if ok else []


def blind_scores(references=False):
    judge = ImageJudge(references)
    fields = ["sat", "warm", "light", "blue", "bottom"]
    if references:
        fields.extend(["laion", "nima"])
    scored = []
    for site, day, images in sequences():
        diagnostics = {}
        vals = []
        if images:
            rows = judge.score(images)
            vals = rows[judge.method].tolist()
            diagnostics = rows[fields].median().to_dict()
            diagnostics["original"] = float(rows["rank"].median())
        scored.append(
            {
                "site": site,
                "day": day,
                "frames": vals,
                **diagnostics,
                "median": float(np.median(vals)) if vals else None,
                "peak": max(vals) if vals else None,
            }
        )
    result = {
        "judge_sha": judge.digest,
        "method": judge.method,
        "scores": scored,
    }
    save(OUT / "images.json", json.dumps(result, indent=2, allow_nan=False).encode())
    return pd.DataFrame(scored)


def agreement(group, metric, predictors=PREDICTORS):
    x = group[list(predictors)].to_numpy()
    y = group[metric].to_numpy()
    a, b = np.triu_indices(len(group), 1)
    use = y[a] != y[b]
    if not use.any():
        return None
    signs = np.sign((x[a] - x[b]) * (y[a] - y[b])[:, None])
    rates = ((signs[use] + 1) / 2).mean(0)
    return dict(days=len(y), pairs=int(use.sum()), **dict(zip(predictors, rates)))


def compare(images):
    raw = (OUT / "forecast.json").read_bytes()
    if sha256(raw).hexdigest() != FORECAST_SHA:
        raise ValueError("Unrecognized forecast snapshot")
    forecast = pd.DataFrame(json.loads(raw)["records"])
    data = forecast.merge(
        images, on=["site", "day"], how="outer", validate="one_to_one", indicator=True
    )
    if not (data._merge == "both").all() or len(data) != 62:
        raise ValueError("Unpaired events")
    data = data[(data.day != SCOUT) & data["median"].notna()].sort_values(
        ["site", "day"]
    )
    references = [k for k in ("laion", "nima") if k in data]
    data[
        ["site", "day", *PREDICTORS, "median", "peak", "original", *references]
    ].to_csv(OUT / "pairs.csv", index=False)
    summary = {
        "missing_sequences": int(images["median"].isna().sum()),
        "paired": len(data),
    }
    for site in SITES:
        group = data[data.site == site]
        summary[site] = {
            "image_agreement": agreement(group, "median", ["original", *references]),
            "median": agreement(group, "median"),
            "peak": agreement(group, "peak"),
            "later": agreement(group[group.day >= "2016-05-22"], "median"),
            "exploratory_spearman": group[
                ["median", "sat", "warm", "light", "blue", "bottom"]
            ]
            .corr(method="spearman")["median"]
            .drop("median")
            .to_dict(),
        }
    (OUT / "metrics.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--references", action="store_true", help="Also score with LAION and NIMA"
    )
    compare(blind_scores(parser.parse_args().references))
