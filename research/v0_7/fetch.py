"""NCAR forecast subsets for the Canadian study. Never query by outcome."""

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

DATA = Path(__file__).resolve().parents[2] / "local-data"
OUT = DATA / "saanjh-0.7"
BASE = "https://tds.gdex.ucar.edu/thredds/ncss/grid/files/d084001/"
FIELDS = [
    "Low_cloud_cover_low_cloud_6_Hour_Average",
    "Medium_cloud_cover_middle_cloud_6_Hour_Average",
    "High_cloud_cover_high_cloud_6_Hour_Average",
]
CUTOFF = date(2025, 10, 1)
DAYS = [date(2025, 5, 1) + timedelta(days=i) for i in range(0, 214, 2)]
EXTERNAL = [date(2026, 11, 21) + timedelta(days=i) for i in range(28)]
WINTER = [date(2025, 12, 1) + timedelta(days=i) for i in range(0, 96, 2)]
SEASON = [
    date(2025, 5, 2) + timedelta(days=i)
    for i in range((date(2026, 4, 19) - date(2025, 5, 2)).days + 1)
]


WEST = (55, 44, -133, -111)
EAST = (56, 42, -115, -50)


def path(day, lead, region=WEST):
    if region not in (WEST, EAST):
        raise ValueError("Unknown grid")
    return OUT / ("gfs" if region == WEST else "gfs-east") / f"{day}-{lead}.nc"


def subset(key, region=WEST):
    day, lead = key
    target = path(day, lead, region)
    if target.exists():
        return True
    d = day.strftime("%Y%m%d")
    url = BASE + f"{d[:4]}/{d}/gfs.0p25.{d}12.f{lead:03}.grib2?"
    north, south, west, east = region
    url += urlencode(
        {
            "var": ",".join(FIELDS),
            "north": north,
            "south": south,
            "west": west,
            "east": east,
            "accept": "netcdf",
        }
    )
    for attempt in range(3):
        time.sleep(1)
        try:
            with urlopen(url, timeout=90) as f:
                raw = f.read(500000)
            size = 12 * (4 * (north - south) + 1) * (4 * (east - west) + 1)
            if not raw.startswith(b"CDF") or not size < len(raw) < size + 20000:
                raise ValueError("Unexpected NCSS subset")
            tmp = target.with_suffix(".tmp")
            tmp.write_bytes(raw)
            tmp.replace(target)
            return True
        except (OSError, ValueError) as exc:
            if isinstance(exc, HTTPError) and exc.code in (400, 403, 404):
                print(key, exc, exc.read(140), flush=True)
                return False
            if attempt == 2:
                print(key, exc, flush=True)
            else:
                if getattr(exc, "code", 0) == 429:
                    time.sleep(max(60, int(exc.headers.get("Retry-After", "60"))))
                else:
                    time.sleep(2**attempt)
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true", required=True)
    span = parser.add_mutually_exclusive_group()
    span.add_argument("--winter", action="store_true")
    span.add_argument(
        "--season", action="store_true", help="Complete the available SkyPixel season"
    )
    args = parser.parse_args()
    (OUT / "gfs").mkdir(exist_ok=True, parents=True)
    days = SEASON if args.season else (WINTER if args.winter else DAYS + EXTERNAL)
    keys = [(d, h) for d in days for h in (12, 18)]
    if not subset(keys[0]):
        raise SystemExit("Check first grid")
    with ThreadPoolExecutor(3) as pool:
        success = 0
        for i, ok in enumerate(pool.map(subset, keys), 1):
            success += ok
            if i % 15 == 0:
                print(success, "available of", i, flush=True)
    if success != len(keys):
        raise SystemExit("Incomplete grid cache")
