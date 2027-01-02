"""Read-only, in-memory comparison for private Saanjh website contributions."""

import argparse
import json
import logging
import re
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
from io import BytesIO
from statistics import median

import numpy as np
from PIL import Image

from research.sky_study.common import save

from . import calibrate as v6
from .adjust import HIGH, transform
from .camera_model import original
from .high_scores import read_mapping
from .oof import CACHE

# isort: split
# v6 loads the existing offline model paths before these imports.
from benchmark import HIGH as PROMISING, ranking
from community import bundle, shared_entries
from feedback import import_feedback
from records import connect
from sky import VERSION, WIDE_VERSIONS
from twilight import forecast


def colour(jpeg):
    """Approximate the browser's colour summary from the consented server copy."""
    if not isinstance(jpeg, bytes) or not 0 < len(jpeg) <= 4 * 1024 * 1024:
        raise ValueError("Unexpected private image size")
    with Image.open(BytesIO(jpeg), formats=["JPEG"]) as im:
        if max(im.size) > 1024 or im.mode not in ("RGB", "L"):
            raise ValueError("Unexpected private image dimensions")
        rgb = np.asarray(im.convert("RGB").resize((64, 64)), dtype=float)[:48]
    bright = rgb.max(axis=-1) >= 35
    if not bright.any():
        return None
    pixels = rgb[bright]
    r, g, b = pixels.T
    peak = pixels.max(axis=1)
    return {
        "warm_fraction": float(((r > 1.12 * g) & (r > 1.08 * b)).mean()),
        "saturation": float((1 - pixels.min(axis=1) / peak).mean()),
    }


def private_jpeg(observer, stamp):
    # The API assigns the identical opaque ID and revision to both objects.
    from vercel.blob import sync as blob

    if not re.fullmatch("[a-f0-9]{64}", observer) or type(stamp) is not int:
        raise ValueError("Invalid photo linkage")
    return blob.get_blob(f"photos/v1/{observer}/{stamp}.jpg", access="private").body


def validate(entry):
    """Use a separate database per contribution so other visitors can never supply its weather."""
    if (
        type(entry["observedAt"]) is not int
        or entry["photo"] is not None
        or any(
            f["version"] not in WIDE_VERSIONS
            or f.get("warnings") != []
            or type(f["fetchedAt"]) is not int
            for f in entry["forecasts"]
        )
    ):
        raise ValueError("Unexpected contribution")
    with closing(connect(":memory:")) as db:
        import_feedback(db, bundle(entry), "private")
        row = db.execute("SELECT site,day,stars FROM ratings").fetchone()
        # Compare the last forecast this person actually saved, never choose
        # among issues by score, GFS availability or eventual outcome.
        saved = db.execute(
            "SELECT asof,payload FROM forecasts ORDER BY asof DESC,version DESC LIMIT 1"
        ).fetchone()
        return (
            (row["site"], row["day"]),
            row["stars"],
            json.loads(saved["payload"]) if saved else None,
        )


def rescore(payloads, mapping):
    # The deployed site saves instantaneous cloud layers. Two six-hour
    # windows cannot be reconstructed from the short twilight frames.
    from model import field

    weather = np.stack([field(p["data"]["models"]["gfs_global"]) for p in payloads])
    model = original("single")
    if any(p["day"] <= max(model["through"], mapping["through"]) for p in payloads):
        raise ValueError("Date overlaps fit")
    raw = v6.predict(model, v6.features(weather)).saanjh
    adjusted = transform(mapping, raw)
    return {
        "original_percentile": adjusted.percentile.to_numpy() * 100,
        "adjusted_score": adjusted.adjusted.to_numpy() * 100,
    }


def standard_score(payload):
    if payload["version"] == VERSION:
        return payload["index"]
    # Reconstruct v0.5 using only the weather saved with this older forecast.
    return forecast(
        payload["data"], datetime.fromisoformat(payload["sunset"]),
        payload["bearing"], payload["lead_minutes"], version=VERSION,
    )["index"]


def summary(scores, labels, cutoff=100 * HIGH):
    scores = np.asarray(scores, dtype=float)
    good = np.asarray(labels, dtype=bool)
    if good.shape != scores.shape or not np.all((scores >= 0) & (scores <= 100)):
        raise ValueError("Invalid forecast scores")
    high = scores >= cutoff
    return {
        "average_score": round(float(scores.mean()), 1),
        "high_correct": int((high & good).sum()),
        "false_high": int((high & ~good).sum()),
        f"worthwhile_below_{cutoff:g}": int((~high & good).sum()),
        "ranking_auc": ranking(list(zip(scores, labels, strict=True))),
    }


def photo_summary(images):
    # Reduce multiple visitors to one value per place and date. No image
    # statistic ever contributes to a forecast or supplies an outcome label.
    rows = []
    for reviews in images.values():
        votes = sum(1 if s >= 4 else -1 for s, _ in reviews)
        if votes:
            rows.append(
                (
                    votes > 0,
                    {
                        k: median(x[k] for _, x in reviews)
                        for k in ("warm_fraction", "saturation")
                    },
                )
            )
    report = {"evenings": len(rows)}
    for key in ("warm_fraction", "saturation"):
        report[key + "_auc"] = ranking([(x[key], y) for y, x in rows])
    return report


def evaluate(entries, mapping, *, load_photo=private_jpeg, score=rescore, summarize_pairs=None):
    counts = Counter(
        latest=0,
        consented=0,
        unpaired=0,
        with_forecast=0,
        no_full_gfs=0,
        photo_opt_ins=0,
        photo_received=0,
        photo_unavailable=0,
        photo_dark=0,
        photo_with_forecast=0,
        invalid=0,
        excluded_consent=0,
        paired_ties=0,
    )
    groups = defaultdict(list)
    photos = defaultdict(list)
    stars = Counter()
    seen = set()
    for observer, entry in entries:
        if observer in seen:
            raise ValueError("Expected latest revision per contribution")
        seen.add(observer)
        counts["latest"] += 1
        if entry.get("consent") is not True:
            counts["excluded_consent"] += 1
            continue
        try:
            key, rating, payload = validate(entry)
        except (
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            OverflowError,
            AttributeError,
        ):
            counts["invalid"] += 1
            continue
        counts["consented"] += 1
        stars[rating] += 1
        if payload is None:
            counts["unpaired"] += 1
        else:
            counts["with_forecast"] += 1
            if len(payload["data"]["models"].get("gfs_global", [])) != 16:
                counts["no_full_gfs"] += 1
            else:
                groups[key].append((rating, payload))
        if entry.get("photoConsent") is not True:
            continue
        counts["photo_opt_ins"] += 1
        try:
            values = colour(load_photo(observer, entry["observedAt"]))
        except Exception:  # noqa: BLE001 - keep SDK errors and identifying paths private
            # A partial submission can leave a valid rating without its photo.
            # Errors may contain private paths, so only count them.
            counts["photo_unavailable"] += 1
            continue
        counts["photo_received"] += 1
        if values is None:
            counts["photo_dark"] += 1
            continue
        photos[key].append((rating, values))
        if payload is not None:
            counts["photo_with_forecast"] += 1

    selected = []
    labels = []
    medians = []
    for group in groups.values():
        vote = sum(1 if s >= 4 else -1 for s, _ in group)
        if vote == 0:
            counts["paired_ties"] += 1
            continue
        selected.append(
            max((p for _, p in group), key=lambda x: (x["asof"], x["version"]))
        )
        labels.append(vote > 0)
        medians.append(median(s for s, _ in group))
    comparisons, promising, issued_only = {}, {}, {}
    issued = [i for i, p in enumerate(selected) if p["version"] == VERSION]
    if selected:
        forecasts = score(selected, mapping)
        # Historical v0.4 and v0.5 scores are deliberately labelled as issued.
        forecasts["issued"] = [p["index"] for p in selected]
        forecasts["v05"] = [standard_score(p) for p in selected]
        comparisons = {
            name: summary(values, labels) for name, values in forecasts.items()
        }
        for name in ("v05", "adjusted_score"):
            values = forecasts[name]
            promising[name] = summary(values, labels, PROMISING)
            if issued:
                issued_only[name] = summary(
                    [values[i] for i in issued], [labels[i] for i in issued], PROMISING
                )
    result = {
        "submissions": dict(counts),
        "worthwhile_ratings": stars[4] + stars[5],
        "paired_evenings": len(labels),
        "paired_worthwhile": sum(labels),
        "issued_v05": len(issued),
        "issued_v05_worthwhile": sum(labels[i] for i in issued),
        "distinct_paired_dates": len({p["day"] for p in selected}),
        "comparison_at_80": comparisons,
        "comparison_at_65": promising,
        "issued_v05_only_at_65": issued_only,
        "photo_review": photo_summary(photos),
    }
    if selected and summarize_pairs is not None:
        result["paired_summary"] = summarize_pairs(forecasts, labels, medians)
    return result


def run(digest):
    mapping = read_mapping(digest)["single"]
    results = evaluate(shared_entries(), mapping)
    save(CACHE / "visitors.json", results)
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluate", required=True, metavar="MAPPING_SHA256")
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        run(args.evaluate)
    except Exception as error:  # noqa: BLE001 - redact private SDK exceptions at the CLI boundary
        # Blob SDK exceptions can include object paths and request information.
        raise SystemExit("Private evaluation failed: " + type(error).__name__) from None
