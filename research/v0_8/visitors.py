"""Private aggregate-only comparison using the existing consent and revision workflow."""

import argparse
import json
import logging
from datetime import datetime

import numpy as np

from research.sky_study.common import save
from research.v0_7 import visitors
from research.v0_7.camera_model import verified
from research.v0_7.export_browser import DIGEST

from . import OUT
from .model import predict

# isort: split
from model import field


def scores(payloads, mapping, bundle):
    result = visitors.rescore(payloads, mapping)
    data = [field(p["data"]["models"]["gfs_global"]) for p in payloads]
    result["v08"] = 100 * predict(bundle["model"], data)
    result["local08"] = 100 * predict(bundle["local"], data, local=True)
    for p in payloads:
        previous = visitors.forecast(
            p["data"],
            datetime.fromisoformat(p["sunset"]),
            p["bearing"],
            p["lead_minutes"],
        )
        for name in ("legacy", "v02", "v03", "v04"):
            result.setdefault(name, []).append(previous[name + "_index"])
    return result


def paired(forecasts, labels, medians):
    # A diagnostic linear scale only. Camera ranks are not predicted star ratings.
    anchors = 25 * (np.asarray(medians) - 1)
    comparison = {}
    for name, values in forecasts.items():
        if name == "issued":
            continue
        distance = np.abs(anchors - np.array(values))
        comparison[name] = {
            **visitors.summary(values, labels, 65),
            "mean_absolute_gap": round(float(distance.mean()), 1),
            "within_one_star": int((distance <= 25).sum()),
        }
    return comparison


def run(digest):
    bundle = verified(OUT / "frozen.json", digest)
    mapping = visitors.read_mapping(DIGEST)["single"]
    results = visitors.evaluate(
        visitors.shared_entries(),
        mapping,
        score=lambda p, m: scores(p, m, bundle),
        summarize_pairs=paired,
    )
    save(OUT / "visitors.json", results)
    print(
        json.dumps(
            {
                "counts": results["submissions"],
                "pairs": results["paired_evenings"],
                "good": results["paired_worthwhile"],
                "comparison": results.get("paired_summary"),
            },
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluate", required=True)
    logging.disable(logging.CRITICAL)
    try:
        run(parser.parse_args().evaluate)
    except Exception as exc:  # noqa: BLE001 - never print private SDK paths
        raise SystemExit("Private comparison failed: " + type(exc).__name__) from None
