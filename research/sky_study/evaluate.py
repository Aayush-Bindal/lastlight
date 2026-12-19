"""Join sealed predictions to camera targets and report matched comparisons."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from statistics import median

from scipy.stats import spearmanr

from .common import OUT, SITES, days, decision, event, save
from .forecast import METHODS


def joined(digest):
    raw = (OUT / "predictions.json").read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Forecast digest mismatch")
    preds = json.loads(raw)
    if (
        sha256((OUT / "manifest.json").read_bytes()).hexdigest()
        != preds["manifest_sha256"]
    ):
        raise ValueError("Manifest changed")
    targets = json.loads((OUT / "camera-targets.json").read_bytes())
    actual = {(r["site"], r["day"]): r for r in targets}
    if len(actual) != len(targets):
        raise ValueError("Repeated target")
    counts = Counter()
    pairs = []
    for (day, site), r in zip(
        ((d, s) for d in days() for s in SITES), preds["events"], strict=True
    ):
        if (r["day"], r["site"], r["decision"], r["sunset"]) != (
            str(day),
            site,
            decision(day).isoformat(),
            event(site, day)[0].isoformat(),
        ):
            raise ValueError("Invalid schedule")
        obs = actual.get((site, str(day)))
        est = r["estimate"]
        if not obs:
            counts["no_camera"] += 1
        if not est:
            counts["no_estimate"] += 1
        elif any(est["predictions"][k] is None for k in METHODS):
            counts["partial"] += 1
        elif obs:
            pairs.append((obs, est["predictions"]))
    return counts, pairs


def compare(pairs):
    output = {"n": len(pairs)}
    if len(pairs) < 5:
        return output
    y = [o["change"] for o, p in pairs]
    for k in METHODS:
        x = [p[k]["score"] for o, p in pairs]
        rho = (
            float(spearmanr(x, y).statistic)
            if len(set(x)) > 1 and len(set(y)) > 1
            else None
        )
        output[k] = round(rho, 3) if rho is not None else None
    for key in ("fixed", "saturation", "brightness"):
        values = [o[key] for o, _ in pairs]
        output[key + "_vs_change"] = (
            round(float(spearmanr(values, y).statistic), 3)
            if len(set(values)) > 1 and len(set(y)) > 1
            else None
        )
    if len(pairs) >= 10:
        top = sorted(pairs, key=lambda pair: pair[0]["change"])[-10:]
        output["no_red_excess_in_top_ten"] = sum(o["fixed"] == 0 for o, _ in top)
    timed = [
        (o["peak_min"], p["motion"]["peak"])
        for o, p in pairs
        if p["motion"]["peak"] is not None
    ]
    if timed:
        output["timing"] = {
            "n": len(timed),
            "motion_median_abs_error": median(abs(a - b) for a, b in timed),
            "sunset_median_abs_error": median(abs(a) for a, b in timed),
        }
    return output


def run(digest):
    counts, pairs = joined(digest)
    report = dict(digest=digest, matched=len(pairs), excluded=dict(counts))
    for s in SITES:
        report[s] = {
            m: compare(
                [(o, p) for o, p in pairs if o["site"] == s and o["day"].startswith(m)]
            )
            for m in ("2025-10", "2025-11", "2025")
        }
    save(OUT / "satellite-results.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("digest", help="Pre-outcome SHA-256 from forecast")
    run(parser.parse_args().digest)
