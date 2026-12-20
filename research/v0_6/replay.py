"""India research replay from one archived 00 UTC GFS run per day."""

import argparse
import json
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256

import joblib
import numpy as np
from archive_rows import OUT
from model import VERSION, predict
from sky import coordinates, sample_points, sunset
from temporal import temporal_features
from weather import FIELDS, PAST, download


def blocks(payload, points, run):
    if (
        not isinstance(payload, list)
        or len(payload) != len(points)
        or len(points) != 16
    ):
        raise ValueError("Need all 16 forecast locations")
    arrays = []
    for part, (lat, lon) in zip(payload, points, strict=True):
        if (
            part["utc_offset_seconds"] != 0
            or not max(abs(part["latitude"] - lat), abs(part["longitude"] - lon)) <= 0.4
        ):
            raise ValueError("Unexpected grid or time zone")
        h = part["hourly"]
        times = h["time"]
        if len(set(times)) != len(times):
            raise ValueError("Duplicate forecast times")
        indices = [times.index(int(run.timestamp()) + 3600 * i) for i in range(6, 19)]
        cols = []
        for key in FIELDS[:3]:
            name = key if key in h else key + "_gfs_global"
            if part["hourly_units"][name] != "%":
                raise ValueError("Expected cloud percentages")
            samples = [h[name][i] for i in indices]
            if not all(type(v) in (float, int) and 0 <= v <= 100 for v in samples):
                raise ValueError("Missing or invalid hourly cloud layer")
            cols.append(samples)
        arrays.append(np.transpose(cols))
    x = np.array(arrays, dtype=float) / 100
    # Trapezoidal approximation of two six-hour means using 13 hourly forecasts.
    intervals = (x[:, :-1] + x[:, 1:]) / 2
    return intervals[:, :6].mean(1), intervals[:, 6:].mean(1)


def cloud_windows(site, day, fetch=False):
    target, bearing = sunset(day, *coordinates(site))
    points = sample_points(*coordinates(site), bearing, wide=True)
    run = datetime.combine(day, time(), UTC)
    decision = target - timedelta(hours=3)
    if decision < run + timedelta(hours=8) or decision > datetime.now(UTC):
        raise ValueError(
            "Need a past decision with at least eight hours since initialization"
        )
    query = {
        "run": run.strftime("%Y-%m-%dT%H:%M"),
        "models": "gfs_global",
        "latitude": ",".join(str(p[0]) for p in points),
        "longitude": ",".join(str(p[1]) for p in points),
        "hourly": ",".join(FIELDS[:3]),
        "cell_selection": "nearest",
        "timeformat": "unixtime",
    }
    cache = (
        OUT
        / "runs"
        / (sha256(json.dumps(query, sort_keys=True).encode()).hexdigest() + ".json")
    )
    if cache.exists():
        saved = json.loads(cache.read_text())
        if saved["query"] != query:
            raise ValueError("Different cached forecast")
        data = saved["data"]
    elif fetch:
        data = download(PAST, query)
    else:
        raise FileNotFoundError("No archived run cached. Add --fetch to retrieve it.")
    first, second = blocks(data, points, run)
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True, parents=True)
        tmp = cache.with_suffix(".tmp")
        tmp.write_text(json.dumps({"query": query, "data": data}, allow_nan=False))
        tmp.replace(cache)
    return first, second, run, decision, target


def inputs(site, day, fetch=False):
    first, second, run, decision, target = cloud_windows(site, day, fetch)
    lead = (target - run).total_seconds() / 3600
    return (
        temporal_features(first[None], second[None], np.array([lead])),
        run,
        decision,
        target,
    )


def replay(bundle, site, day, fetch=False):
    x, run, decision, target = inputs(site, day, fetch)
    s = predict(bundle, x).iloc[0]
    return {
        "model": VERSION,
        "site": site,
        "sunset": target.isoformat(),
        "decision": decision.isoformat(),
        "cycle": run.isoformat(),
        "source": "Modified Open-Meteo GFS Global single run (CC BY 4.0)",
        "index": round(float(s.saanjh) * 100, 1),
        "activity_signal": round(float(s.event), 4),
        "relative_position": round(float(s.order), 4),
        "warning": "Research replay. Assumes eight-hour availability. Hourly averages approximate the US archive. Unvalidated in India.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site")
    parser.add_argument("days", nargs="+", type=date.fromisoformat)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    bundle = joblib.load(OUT / "temporal.joblib")
    for day in args.days:
        print(
            json.dumps(replay(bundle, args.site, day, args.fetch), allow_nan=False),
            flush=True,
        )
