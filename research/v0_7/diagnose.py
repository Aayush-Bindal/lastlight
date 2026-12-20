"""Read-only replay on cached Indian forecasts, separate from fitting or evaluation."""

import argparse
import json
from datetime import date

import numpy as np
import pandas as pd

from . import calibrate as v6
from . import camera_model as camera
from .adjust import transform
from .fetch import DATA, OUT
from .high_scores import read_mapping
from .winter import LOCK


def diagnose(site, day, original, change, mappings, snapshot_path=None):
    # Import after the legacy research path is initialized by calibrate.
    from predict import snapshot
    from replay import cloud_windows
    from sky import coordinates

    first, second, run, decision, target = cloud_windows(site, day)
    hours = (target - run).total_seconds() / 3600
    single = v6.features((first if hours < 12 else second)[None])
    temporal = v6.temporal.temporal_features(
        first[None], second[None], np.array([hours])
    )
    x = camera.design(single, temporal)
    record = {
        "day": str(day),
        "cycle": run.isoformat(),
        "decision": decision.isoformat(),
    }

    def add(key, variant, frame):
        forecast = v6.predict(camera.original(variant), frame)
        row = v6.apply(mappings[variant], forecast).iloc[0]
        for name in ("saanjh", "percentile", "event", "anchored"):
            record[key + "_" + name] = row[name]

    if snapshot_path:
        _, data, cube = snapshot(json.loads(snapshot_path.read_bytes()), str(day))
        if data["run_utc"] != run.strftime("%Y-%m-%dT%H:%M") or not np.allclose(
            data["points"][0], coordinates(site), rtol=0, atol=0.001
        ):
            raise ValueError("Snapshot comes from a different run or location")
        add("snapshot", "single", v6.features(cube[None]))
    add("single", "single", single)
    add("temporal", "temporal", temporal)
    record["v07"] = camera.predict(original["models"], x).v07.iat[0]
    record["change"] = camera.predict(change["models"], x).v07.iat[0]
    return record


def adjusted(rows, mapping):
    """Add separate display scores after inference. Never rank the replay rows."""
    result = rows.copy()
    for name in ("single", "temporal", "snapshot"):
        raw = name + "_saanjh"
        if raw not in rows:
            continue
        present = rows[raw].notna()
        key = "single" if name == "snapshot" else name
        scores = transform(mapping[key], rows.loc[present, raw])
        np.testing.assert_allclose(
            scores.percentile,
            rows.loc[present, name + "_percentile"],
            rtol=0,
            atol=1e-9,
        )
        result.loc[present, name + "_adjusted"] = scores.adjusted.to_numpy()
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("site")
    parser.add_argument("digest", help="Verified winter run")
    parser.add_argument(
        "--adjust", metavar="MAPPING_SHA256", help="Add the calibrated research scores"
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--days", nargs="+", type=date.fromisoformat)
    src.add_argument(
        "--manifest",
        help="Local JSON list with day and optional snapshot paths under local-data",
    )
    args = parser.parse_args()
    change = camera.verified(LOCK, args.digest)
    original = camera.verified(camera.FREEZE, change["parent"])
    mappings = {
        v: json.loads((OUT / f"{v}-mapping.json").read_bytes()) for v in v6.VARIANTS
    }
    cases = [(day, None) for day in args.days or []]
    if args.manifest:
        manifest = (DATA / args.manifest).resolve()
        if not manifest.is_relative_to(DATA.resolve()):
            raise ValueError("Expected a manifest under local-data")
        for row in json.loads(manifest.read_bytes()):
            path = (DATA / row["snapshot"]).resolve() if row.get("snapshot") else None
            if path and not path.is_relative_to(DATA.resolve()):
                raise ValueError("Unexpected snapshot path")
            cases.append((date.fromisoformat(row["day"]), path))
    if not cases:
        raise ValueError("No dates to replay")
    results = pd.DataFrame(
        [diagnose(args.site, d, original, change, mappings, path) for d, path in cases]
    )
    if args.adjust:
        results = adjusted(results, read_mapping(args.adjust))
    results.to_csv(
        OUT / ("diagnostic-adjusted.csv" if args.adjust else "diagnostic.csv"),
        index=False,
    )
    print("Research indices x100. No beauty probabilities.")
    print(
        (100 * results.set_index("day").drop(columns=["cycle", "decision"]))
        .round(1)
        .to_string()
    )


if __name__ == "__main__":
    main()
