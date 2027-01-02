"""Score a fixed Burnaby calendar from weather only. Reads no camera outcomes."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import joblib
import numpy as np
import pandas as pd

from research.v0_7 import calibrate as v6
from research.v0_7 import camera_model as camera
from research.v0_7.adjust import transform
from research.v0_7.export_browser import DIGEST
from research.v0_7.fetch import EXTERNAL
from research.v0_7.high_scores import read_mapping
from research.v0_7.transfer import MODEL_SHA
from research.v0_7.winter import LOCK

from . import DAYS, OUT, POINT, ROOT
from .runs import MODELS, get, query

# isort: split
# The research modules above set up the legacy benchmark import paths.
from archive_rows import baseline
from features import features
from replay import blocks
from train import INPUTS, PROBS, select
from twilight import forecast
from weather import retrieve

LEAD = 50
CYCLE_HOUR = 12


def replay(day):
    target, points, _ = query(day, "gfs_global")
    from sky import sunset

    _, bearing = sunset(day, *POINT)
    cutoff = target - timedelta(minutes=LEAD)
    run = datetime.combine(day, datetime.min.time(), UTC).replace(hour=CYCLE_HOUR)
    hours = (target - run).total_seconds() / 3600
    if cutoff < run + timedelta(hours=8) or not 6 <= hours < 18:
        raise ValueError("Outside replay cycle")
    payloads = {model: get(day, model) for model in MODELS}

    def cached(url, params):
        model = params["models"]
        expected = query(day, model)[2]
        if any(params[k] != v for k, v in expected.items() if k != "hourly"):
            raise ValueError("Archive query differs from site")
        return payloads[model][0]

    weather = retrieve(points, target, asof=cutoff, fetch=cached)
    if set(weather["models"]) != set(MODELS) or any(
        len(cells) != 16
        or set(weather["windows"][key]) != {"-15", "10"}
        or any(len(side) != 16 for side in weather["windows"][key].values())
        for key, cells in weather["models"].items()
    ):
        raise ValueError("Incomplete replay")
    return target, points, bearing, run, hours, payloads, weather


def inputs(day):
    target, points, bearing, run, hours, payloads, weather = replay(day)
    cutoff = target - timedelta(minutes=LEAD)
    prediction = forecast(weather, target, bearing, LEAD)
    row = dict(
        day=str(day),
        cutoff=cutoff.astimezone(UTC).isoformat(),
        sunset=target.astimezone(UTC).isoformat(),
        profiles=prediction["profile_points"],
        legacy=prediction["legacy_index"],
        v02=prediction["v02_index"],
        v03=prediction["v03_index"],
        v04=prediction["v04_index"],
        v05=prediction["index"],
        **prediction["model_indices"],
    )
    row.update({k + "_utc": v[1] + "Z" for k, v in payloads.items()})
    raw = payloads["gfs_global"][0]
    early, late = blocks(raw, points, run)
    single = early if hours < 12 else late
    values = []
    for part, layers in zip(raw, single, strict=True):
        h = part["hourly"]
        name = "cloud_cover" if "cloud_cover" in h else "cloud_cover_gfs_global"
        if part["hourly_units"][name] != "%":
            raise ValueError("Total cover not in percent")
        key = 6 if hours < 12 else 12
        totals = [
            h[name][h["time"].index(int(run.timestamp()) + 3600 * i)]
            for i in range(key, key + 7)
        ]
        if any(v is None or not 0 <= v <= 100 for v in totals):
            raise ValueError("Invalid total cover")
        values.append(
            [np.average(totals, weights=[0.5, 1, 1, 1, 1, 1, 0.5]), *(100 * layers)]
        )
    snapshot = np.array(
        [[c["low"], c["mid"], c["high"]] for c in weather["models"]["gfs_global"]]
    )
    return row, features(values, bearing), early, late, hours, snapshot


def score(days):
    rows, prior, first, second, hours, snap = zip(
        *(inputs(d) for d in days), strict=True
    )
    df = pd.DataFrame(rows)
    x = pd.DataFrame(prior)[INPUTS]
    df["p1_cloud"] = 100 - x.total
    phase1 = joblib.load(ROOT / "local-data/weather-study/gfs/models.joblib")["models"]
    for name, model in phase1.items():
        values = select(x, name)
        df["p1_" + name] = (
            100 * model.predict_proba(values)[:, 1]
            if name in PROBS
            else model.predict(values)
        )
    first, second, hours = map(np.asarray, (first, second, hours))
    single = v6.features(np.where((hours < 12)[:, None, None], first, second))
    temporal = v6.temporal.temporal_features(first, second, hours)
    designs = camera.design(single, temporal)
    mappings = read_mapping(DIGEST)
    for key, raw in [
        ("snapshot", v6.predict(camera.original("single"), v6.features(snap)).saanjh),
        ("single", designs.single),
        ("temporal", designs.temporal),
    ]:
        curve = transform(mappings["temporal" if key == "temporal" else "single"], raw)
        df[key + "_index"] = 100 * raw
        df[key + "_percentile"] = 100 * curve.percentile
        df[key + "_adjusted"] = 100 * curve.adjusted
    change = camera.verified(LOCK, MODEL_SHA)
    old = camera.verified(camera.FREEZE, change["parent"])
    for key, bundle in [("original", old), ("change", change)]:
        pred = camera.predict(bundle["models"], designs)
        df["v07_" + key] = 100 * pred.v07
        df["v07_" + key + "_weather"] = 100 * pred.weather
    df["open"] = 100 * designs.open
    df["broken"] = 100 * designs.broken
    df["low_gap"] = 100 * (1 - designs.low)
    df["v05_reduced"] = [
        100 * baseline(a if h < 12 else b)
        for a, b, h in zip(first, second, hours, strict=True)
    ]
    if not np.isfinite(df.select_dtypes("number")).all().all():
        raise ValueError("Invalid weather score")
    return df


def freeze():
    df = score(DAYS)
    records = []
    for day in DAYS:
        file = OUT / "goes" / f"{day}.json"
        item = json.loads(file.read_bytes())
        if item["day"] != str(day) or datetime.fromisoformat(
            item["cutoff"]
        ) != datetime.fromisoformat(df.loc[df.day == str(day), "cutoff"].item()):
            raise ValueError("Satellite mismatch")
        records.append({"sat_" + k: 100 * v for k, v in item["scores"].items()})
    df = df.join(pd.DataFrame(records))
    # Repeat the previous native GFS comparison on its original calendar only.
    old = camera.inputs([("burnaby", day) for day in EXTERNAL])
    for key, mapping in read_mapping(DIGEST).items():
        if key in ("single", "temporal"):
            old["ncar_" + key] = 100 * transform(mapping, old[key]).adjusted
    df = df.merge(
        old[["day", "ncar_single", "ncar_temporal"]],
        on="day",
        how="left",
        validate="1:1",
    )
    path = OUT / "forecasts.csv"
    df.to_csv(path, index=False)
    print(len(df), "forecasts", sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    freeze()
