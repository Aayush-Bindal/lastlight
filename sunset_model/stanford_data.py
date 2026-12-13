"""Offline research only. Cache Stanford labels and matched ERA5 reanalysis."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from sky import UTC, sample_points, sunset
from weather import FIELDS, download

ROOT = Path(__file__).resolve().parents[1] / "local-data" / "stanford"
SOURCE = "https://cs.stanford.edu/~emmap1/sunsets/supplementary_information.zip"
CSV_SHA = "74337e2d568f2bb5980a03103523448f969f28edbde5bbf86f97e6f13bde67f0"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
HOURLY = FIELDS + ["cloud_cover"]
# Representative downtown points. Never pass these through the India-only site selector.
CITIES = {
    "Los_Angeles": (34.0522, -118.2437, "Los_Angeles"),
    "San_Francisco": (37.7749, -122.4194, "Los_Angeles"),
    "Chicago": (41.8781, -87.6298, "Chicago"),
    "Miami": (25.7617, -80.1918, "New_York"),
    "Philadelphia": (39.9526, -75.1652, "New_York"),
    "NYC": (40.7128, -74.0060, "New_York"),
    "San_Diego": (32.7157, -117.1611, "Los_Angeles"),
    "Boston": (42.3601, -71.0589, "New_York"),
    "Washington_DC": (38.9072, -77.0369, "New_York"),
    "Seattle": (47.6062, -122.3321, "Los_Angeles"),
}


def labels(fetch=False):
    path = ROOT / "sunset_quality_scores.csv"
    if not path.exists() and fetch:
        with urlopen(SOURCE, timeout=45) as response:
            with ZipFile(io.BytesIO(response.read(4_000_000))) as archive:
                raw = archive.read("supplementary_information/sunset_quality_scores.csv")
    else:
        raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CSV_SHA:
        raise ValueError("Stanford CSV changed. Review it before updating the pinned checksum.")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    results = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        key = row["City"], date.fromisoformat(row["Date"])
        if key in results or key[0] not in CITIES:
            raise ValueError("Duplicate or unknown city-date")
        results[key] = {"0.0": 0, "1.0": 1}[row["Good Sunset"]]
    return results


def geometry(city, day):
    lat, lon, zone = CITIES[city]
    t, bearing = sunset(day, lat, lon)
    target = t.astimezone(ZoneInfo("America/" + zone))
    if target.date() != day:
        raise ValueError("Local sunset date mismatch")
    return target, bearing, sample_points(lat, lon, bearing, wide=True)


def grid(point):
    return tuple(round(x * 4) / 4 for x in point)


def batches(events):
    # Deduplicate exact quarter-degree grid cells, not dates or viewing angles.
    slots = defaultdict(set)
    for city, day in events:
        target, _, points = geometry(city, day)
        stamp = int(target.timestamp())
        first, last = (stamp - 900) // 3600, (stamp + 600 + 3599) // 3600
        for h in range(first, last + 1):
            utc_day = datetime.fromtimestamp(h * 3600, UTC).date()
            slots[city, utc_day].update(map(grid, points))
    for city in sorted(CITIES):
        days = sorted(day for name, day in slots if name == city)
        while days:
            start = days[0]
            cells = set()
            while days and (days[0] - start).days < 14:
                end = days.pop(0)
                cells.update(slots[city, end])
            points = sorted(cells)
            for i in range(0, len(points), 40):
                yield city, start, end, points[i:i+40]


def params(start, end, points):
    return dict(latitude=",".join(str(p[0]) for p in points),
                longitude=",".join(str(p[1]) for p in points),
                start_date=str(start), end_date=str(end), models="era5",
                hourly=",".join(HOURLY), timeformat="unixtime", timezone="GMT",
                elevation=",".join(["nan"] * len(points)), cell_selection="nearest")


def validate(data, start, end, points):
    if len(data) != len(points):
        raise ValueError("Missing location in ERA5 response")
    begin = int(datetime.combine(start, datetime.min.time(), UTC).timestamp())
    times = list(range(begin, begin + ((end-start).days+1)*86400, 3600))
    for item, point in zip(data, points):
        if max(abs(item[k] - x) for k, x in zip(("latitude", "longitude"), point)) > .01:
            raise ValueError(f"ERA5 grid mismatch for {point}")
        hourly = item["hourly"]
        if item["utc_offset_seconds"] != 0 or hourly["time"] != times:
            raise ValueError("Unexpected ERA5 time axis")
        for key in HOURLY:
            if len(hourly[key]) != len(times) or item["hourly_units"][key] != ("mm" if key == "precipitation" else "%"):
                raise ValueError(f"Unexpected ERA5 field {key}")


def cache_path(city, start, end, points):
    key = hashlib.sha256(json.dumps(params(start, end, points), sort_keys=True).encode()).hexdigest()[:16]
    return ROOT / f"{city}-{start}-{key}.json.gz"


def fetch_batches(plan):
    missing = [b for b in plan if not cache_path(*b).exists()]
    total = sum(len(b[-1]) for b in missing)
    print(f"{len(missing)} batches, {total} uncached location windows", flush=True)
    if total > 4600:
        raise ValueError("Exceeds research run budget")
    ready = 0
    for number, batch in enumerate(missing, 1):
        city, start, end, points = batch
        path = cache_path(*batch)
        for attempt in range(3):
            time.sleep(max(0, ready - time.monotonic()))
            ready = time.monotonic() + len(points) / 8
            try:
                data = download(ARCHIVE, params(start, end, points))
                break
            except OSError as exc:
                if attempt == 2 or isinstance(exc, HTTPError) and exc.code < 500:
                    raise
                time.sleep(5 * (attempt+1))
        if isinstance(data, dict):
            data = [data]
        validate(data, start, end, points)
        temp = path.with_suffix(".tmp")
        with gzip.open(temp, "wt", encoding="utf8") as stream:
            json.dump(data, stream, allow_nan=False)
        temp.replace(path)
        if number == 1 or number % 10 == 0 or number == len(missing):
            print(f"{number}/{len(missing)} · {city} {start}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="download absent labels and weather")
    args = parser.parse_args()
    events = labels(args.fetch)
    plan = list(batches(events))
    print(f"{len(events)} labels, {sum(events.values())} positive, {len(plan)} weather batches")
    if args.fetch:
        fetch_batches(plan)
