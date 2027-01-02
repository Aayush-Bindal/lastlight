"""Fetch archived weather independently of any camera files or ratings."""

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from urllib.error import HTTPError

from . import DAYS, OUT, POINT, ROOT

sys.path.insert(0, str(ROOT / "sunset_model"))
from sky import sample_points, sunset
from weather import FIELDS, OFFSETS, PAST, PROFILE_FIELDS, download, parse

MODELS = ["gfs_global", "ecmwf_ifs", "icon_global"]


def query(day, model, hour=12):
    target, az = sunset(day, *POINT)
    points = sample_points(*POINT, az, wide=True)
    fields = FIELDS + (
        ["cloud_cover"] + PROFILE_FIELDS if model == "gfs_global" else []
    )
    return (
        target,
        points,
        {
            "latitude": ",".join(str(p[0]) for p in points),
            "longitude": ",".join(str(p[1]) for p in points),
            "timeformat": "unixtime",
            "run": f"{day}T{hour:02}:00",
            "models": model,
            "hourly": ",".join(fields),
            "cell_selection": "nearest",
        },
    )


def get(day, model, fetch=False, hour=12):
    target, points, params = query(day, model, hour)
    path = OUT / "weather" / f"{day}-{model}.json"
    if path.exists():
        stored = json.loads(path.read_bytes())
        hour = datetime.fromisoformat(stored["query"]["run"]).hour
        if hour not in (0, 6, 12) or stored["query"] != query(day, model, hour)[2]:
            raise ValueError("Mismatched query")
        return stored["data"], stored["query"]["run"]
    if not fetch:
        raise FileNotFoundError(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    data = download(PAST, params)
    for delta in OFFSETS:
        parse(data, points, int(target.timestamp()) + delta * 60, model)
    # Keep the same verification times even when the archive lacks the 12Z cycle.
    start = int(
        datetime.combine(day, datetime.min.time(), UTC).replace(hour=12).timestamp()
    )
    for item in data:
        if item["utc_offset_seconds"] != 0:
            raise ValueError("Unexpected timezone")
        h = item["hourly"]
        indices = [h["time"].index(start + i * 3600) for i in range(6, 19)]
        item["hourly"] = {
            key: [values[i] for i in indices] for key, values in h.items()
        }
        if model == "gfs_global":
            for name in ["cloud_cover", *FIELDS[:3]]:
                block = item["hourly"]
                if any(
                    v is None or not 0 <= v <= 100
                    for v in block[name if name in block else name + "_" + model]
                ):
                    raise ValueError("Missing or invalid " + name)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"query": params, "data": data}, allow_nan=False))
    tmp.replace(path)
    return data, params["run"]


def collect():
    for day in DAYS:
        for model in MODELS:
            if (OUT / "weather" / f"{day}-{model}.json").exists():
                continue
            hour = 12
            for attempt in range(5):
                time.sleep(1.6)
                try:
                    get(day, model, True, hour)
                    break
                except ValueError as exc:
                    print(day, model, hour, exc, flush=True)
                    if not hour or "Missing or invalid" not in str(exc):
                        raise
                    hour -= 6
                except HTTPError as exc:
                    print(day, model, exc, flush=True)
                    if (
                        exc.code == 400
                        and hour
                        and "model run is not available" in str(exc)
                    ):
                        hour -= 6
                        continue
                    if exc.code == 400:
                        raise
                    time.sleep(65 if exc.code == 429 else 4)
                except OSError as exc:
                    print(day, model, exc, flush=True)
                    time.sleep(4)
            else:
                raise SystemExit("Resume later")
        print(day, "ready", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", required=True, action="store_true")
    parser.parse_args()
    collect()
