"""Separate, previously inspected camera-score benchmark. Never read weather from the report."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from zoneinfo import ZoneInfo

from scipy.stats import spearmanr

from sunset_model.sky import sunset

from .archive import ROOT, collect, stamps
from .common import DATA, OUT, save
from .forecast import METHODS, predict
from .satellite import grid

CITY = (49.25, -122.97)  # approximate city point only
SCHEDULE = [date(2026, 11, 21) + timedelta(days=i) for i in range(28)]
PATH = OUT / "burnaby-predictions.json"


def get_day(day, fetch):
    t, az = sunset(day, *CITY)
    t = t.astimezone(timezone.utc)
    cutoff = t - timedelta(minutes=50)
    return t, az, collect(day, fetch, cutoff)


def forecast(fetch):
    preds = []
    with ThreadPoolExecutor(5) as pool:
        work = [pool.submit(get_day, d, fetch) for d in SCHEDULE]
        for future in work:
            t, az, record = future.result()
            scans = record["scans"]
            record["estimate"] = None
            if scans:
                grids = [grid([ROOT / k for k in pair], CITY) for pair in scans]
                age = (t - stamps(scans[-1][0])[1]) / timedelta(minutes=1)
                record["estimate"] = predict(grids, CITY[0], az, age)
            preds.append(record)
            print(record["day"], len(scans), flush=True)
    save(PATH, preds)
    print(sha256(PATH.read_bytes()).hexdigest())


def evaluate(digest):
    raw = PATH.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Changed forecast")
    report = (DATA / "skypixel-audit/days.json").read_bytes()
    if (
        sha256(report).hexdigest()
        != "f58f2f3538e8e17db4d4b220be0e81be44fb20dd7eff5b9bd000c60e686460d4"
    ):
        raise ValueError("Unexpected Project Sunshine report version")
    outcomes = {r["date"]: r for r in json.loads(report)["days"]}
    rows = []
    for day, r in zip(SCHEDULE, json.loads(raw), strict=True):
        outcome = outcomes[str(day)]
        if r["day"] != str(day) or outcome["setup_ids"] != ["cm4-window-4"]:
            raise ValueError("Unmatched camera")
        actual = datetime.fromisoformat(
            str(day) + "T" + outcome["sunset_local"]
        ).replace(tzinfo=ZoneInfo("America/Vancouver"))
        if actual - datetime.fromisoformat(r["cutoff"]) < timedelta(minutes=45):
            raise ValueError("Insufficient lead time")
        if r["estimate"] is None:
            continue
        predictions = r["estimate"]["predictions"]
        if not all(predictions.values()):
            continue
        rows.append(
            dict(
                day=str(day),
                warm=outcome["sky"]["warm_sky_percent"],
                **{k: v["score"] for k, v in predictions.items()},
            )
        )
    if len(rows) < 5:
        raise ValueError("Insufficient overlap")

    def corr(k):
        x = [r[k] for r in rows]
        return (
            round(float(spearmanr(x, [r["warm"] for r in rows]).statistic), 3)
            if len(set(x)) > 1
            else None
        )

    stats = dict(digest=digest, n=len(rows), rho={k: corr(k) for k in METHODS})
    print(stats)
    for r in rows:
        if r["day"] in ("2026-11-25", "2026-11-26", "2026-11-27"):
            print(r)
    save(OUT / "burnaby-results.json", dict(summary=stats, rows=rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--evaluate", metavar="DIGEST")
    args = p.parse_args()
    if args.evaluate:
        evaluate(args.evaluate)
    else:
        forecast(args.fetch)
