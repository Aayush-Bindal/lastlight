"""Capture the website score and research comparison locally before sunset. Never backfill a missed cutoff."""

import argparse
import csv
import json
import subprocess
import time
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from math import isfinite
from pathlib import Path

from sunset_model.sky import IST, SITES, VERSION

from . import trial

SCRIPT = Path(__file__).with_suffix(".mjs")
BROWSER = SCRIPT.parents[2] / "lastlight"
OFFLINE = SCRIPT.parents[1] / "v0_6"
FILES = [
    SCRIPT,
    BROWSER / "model.mjs",
    BROWSER / "weather.mjs",
    OFFLINE / "experimental.mjs",
    OFFLINE / "experimental-data.mjs",
]
WINDOW = timedelta(minutes=10)
THRESHOLD = 65


def revision():
    stamp = sha256()
    for path in FILES:
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return stamp.hexdigest()


def now():
    return datetime.now(UTC)


def fetch(site, day):
    run = subprocess.run(
        ["node", str(SCRIPT), str(day), *map(str, SITES[site])],
        check=True,
        capture_output=True,
        timeout=75,
        encoding="utf8",
    )
    return json.loads(run.stdout)


def pair(key, event, packet, stamp, wall):
    site, day = key
    result = packet["result"]
    if (
        result["version"] != VERSION
        or result["kind"] != "live"
        or result["day"] != str(day)
        or tuple(result["point"]) != SITES[site]
        or abs(result["time"] / 1000 - event.timestamp()) > 1
    ):
        raise ValueError("Wrong site, forecast or evening")
    cut = event - trial.LEAD
    received = datetime.fromtimestamp(result["fetchedAt"] / 1000, UTC)
    issued = datetime.fromtimestamp(packet["issued"] / 1000, UTC)
    if not cut - WINDOW <= received <= issued <= wall <= cut:
        raise ValueError("Outside the prospective collection window")
    scores = [result["index"], packet["adjusted"]]
    if len(result["data"]["models"].get("gfs_global", [])) != 16 or any(
        type(s) not in (int, float) or not isfinite(s) or not 0 <= s <= 100
        for s in scores
    ):
        raise ValueError("Incomplete model pair")
    return [
        {
            "site": site,
            "day": str(day),
            "model": model,
            "version": f"{version}@{stamp}/ge{THRESHOLD}",
            "available_utc": received.isoformat(),
            "issued_utc": issued.isoformat(),
            "recommend": "yes" if score >= THRESHOLD else "no",
            "probability": "",
        }
        for model, version, score in zip(
            trial.MODELS, (VERSION, "adjusted-0.6"), scores, strict=True
        )
    ]


def capture(folder, events, key):
    site, day = key
    rows = list(trial.read(folder, "predictions"))
    if key in trial.predictions(rows, events):
        raise ValueError("Already recorded")
    stamp = revision()
    packet = fetch(site, day)
    if revision() != stamp:
        raise ValueError("Browser sources changed during capture")
    additions = pair(key, events[key], packet, stamp, now())
    trial.predictions(rows + additions, events)
    # Keep private weather inputs next to the trial, away from the public site.
    raw = folder / f"{site}-{day}.json"
    with raw.open("x", encoding="utf8") as stream:
        json.dump({"revision": stamp, **packet}, stream, allow_nan=False)
    with (folder / "predictions.csv").open("a", newline="") as stream:
        csv.DictWriter(stream, trial.HEADERS["predictions"]).writerows(additions)
    if key not in trial.seals(folder, events, additions, now(), True):
        raise ValueError("Pair not sealed in time")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("first", type=date.fromisoformat)
    parser.add_argument("length", type=int, choices=range(1, 367), metavar="days")
    parser.add_argument(
        "--today",
        action="store_true",
        help="Wait for today's windows and capture once per site",
    )
    args = parser.parse_args()
    folder = trial.DIR / f"{args.first}-{args.length}"
    events = trial.schedule(args.first, args.length)
    found = trial.predictions(list(trial.read(folder, "predictions")), events)
    today = now().astimezone(IST).date()
    if not args.first <= today < args.first + timedelta(days=args.length):
        raise SystemExit("Today is outside this panel")
    failures = []
    for key, event in sorted(events.items(), key=lambda row: row[1]):
        if key[1] != today or key in found:
            continue
        cut = event - trial.LEAD
        start = cut - WINDOW
        print(
            key[0],
            "IST",
            start.astimezone(IST).time(),
            "to",
            cut.astimezone(IST).time(),
            flush=True,
        )
        if not args.today:
            continue
        while now() < start:
            time.sleep(min(60, max(0, (start - now()).total_seconds())))
        if now() >= cut:
            failures.append(key[0])
            continue
        try:
            capture(folder, events, key)
            print("Sealed", key[0], flush=True)
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            print(key[0], type(error).__name__, "check coverage", flush=True)
            failures.append(key[0])
    if failures:
        raise SystemExit("Missing paired captures: " + ", ".join(failures))


if __name__ == "__main__":
    main()
