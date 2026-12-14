"""Paired research pilot. Query the NPS archive by date and location only."""

import argparse
import json
import re
import sys
from datetime import UTC, date, datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from PIL import Image

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "sunset_model"))
from sky import sunset

OUT = PROJECT / "local-data/camera-study"
NPS = "https://www.nps.gov/airwebcams/"
SITES = {"yose": (37.7061, -119.7061), "seki": (36.5658, -118.7772)}
PACIFIC = ZoneInfo("America/Los_Angeles")
OFFSETS = (-15, 0, 15)


def events():
    for i in range(31):
        day = date(2016, 5, 1) + timedelta(days=i)
        for site, point in SITES.items():
            target, bearing = sunset(day, *point)
            yield site, day, target.astimezone(PACIFIC), bearing


def camera_time(asset):
    # NPS indexes on standard time. Require agreement with its civil time.
    standard = datetime.strptime(
        asset["ImageCreateDateTime"], "%m/%d/%Y %I:%M:%S %p"
    ).replace(tzinfo=timezone(timedelta(hours=-8)))
    civil = standard.astimezone(PACIFIC)
    suffix = "Pacific Daylight Time" if civil.dst() else "Pacific Standard Time"
    local = datetime.strptime(asset["LocalTimeString"], "%m/%d/%Y %I:%M %p " + suffix)
    if local != civil.replace(tzinfo=None, second=0):
        raise ValueError("NPS timestamps disagree")
    return civil


def select(assets, site, target):
    available = {}
    for a in assets:
        key = a["AssetID"]
        if a["LocationCode"].lower() != site or not re.fullmatch(
            r"[a-fA-F0-9-]{36}", key
        ):
            raise ValueError("Unexpected camera or frame identifier")
        stamp = camera_time(a)
        if stamp.date() == target.date():
            available[key] = stamp
    picked = []
    for minutes in OFFSETS:
        aim = target + timedelta(minutes=minutes)
        candidates = [
            (abs((stamp - aim).total_seconds()), key)
            for key, stamp in available.items()
        ]
        if not candidates:
            break
        gap, key = min(candidates)
        if gap <= 450:
            stamp = available.pop(key)
            picked.append(
                {"id": key, "utc": stamp.astimezone(UTC).isoformat(), "offset": minutes}
            )
    return picked


def request(path, body=None):
    req = Request(
        NPS + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json"} if body else {},
    )
    for attempt in range(3):
        sleep(0.5 + attempt * 3)
        try:
            with urlopen(req, timeout=30) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError("Unexpected response size")
            return raw
        except OSError as exc:
            if attempt == 2 or (isinstance(exc, HTTPError) and exc.code < 500):
                raise


def index(site, day, target):
    query = {
        "SearchID": None,
        "Save": False,
        "Operand": {
            "LeftOperand": {
                "MatchType": "Exact",
                "Term": "LocationCode",
                "Attribute": site,
            },
            "RightOperand": {
                "CompareType": "=",
                "Term": "ImageCreateDate",
                "Attribute": f"{day.month}/{day.day}/{day.year}",
            },
            "Operator": "AND",
        },
        "QueryID": None,
        "ActionFilter": "Search",
        "CacheResults": False,
        "RoleFilter": None,
        "SubmitterFilter": None,
        "StatusFilter": "Active",
        "SortTerms": [{"Term": "CreateDate", "Ascending": False}],
        "PageSize": 300,
        "PageNumber": 1,
    }
    result = json.loads(request("api/Search/Execute", query))
    items = result.get("Results") or []
    if len(items) != result["ResultCount"]:
        raise ValueError("Incomplete NPS search result")
    return select([row["Asset"] for row in items], site, target)


def save(path, raw):
    temp = path.with_suffix(".part")
    temp.write_bytes(raw)
    temp.replace(path)


def collect():
    for i, (site, day, target, _) in enumerate(events(), 1):
        folder = OUT / site / str(day)
        folder.mkdir(parents=True, exist_ok=True)
        manifest = folder / "frames.json"
        if manifest.exists():
            frames = json.loads(manifest.read_text())
        else:
            frames = index(site, day, target)
            save(manifest, json.dumps(frames, indent=2).encode())
        for frame in frames:
            key = frame["id"]
            if not re.fullmatch(r"[a-fA-F0-9-]{36}", key):
                raise ValueError("Bad asset ID")
            path = folder / (key + ".jpg")
            if path.exists():
                raw = path.read_bytes()
            else:
                raw = request("GetAsset/" + key + "/proxylores.jpg")
            with Image.open(BytesIO(raw), formats=["JPEG"]) as im:
                if im.width * im.height > 4_000_000:
                    raise ValueError("Unexpected camera resolution")
                im.load()
            digest = sha256(raw).hexdigest()
            if digest != frame.setdefault("sha256", digest):
                raise ValueError("Camera cache changed")
            if not path.exists():
                save(path, raw)
        save(manifest, json.dumps(frames, indent=2).encode())
        status = f"{i}/62 {site} {day} {len(frames)} frames"
        (OUT / "status.txt").write_text(status)
        print(status, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", required=True)
    parser.parse_args()
    collect()
