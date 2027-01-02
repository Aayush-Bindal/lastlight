"""Repeat the 50-minute GOES-18 study without reading the colour report."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from research.sky_study.archive import ROOT, stamps
from research.sky_study.burnaby import CITY, get_day
from research.sky_study.common import save
from research.sky_study.forecast import predict
from research.sky_study.satellite import grid
from research.sky_study.visibility import corrected

from . import DAYS, OUT, POINT


def score(day, fetch):
    if CITY != POINT:
        raise ValueError("Location mismatch")
    t, az, record = get_day(day, fetch)
    scans = record["scans"]
    record["scores"] = {}
    if scans:
        grids = [grid([ROOT / k for k in pair], CITY) for pair in scans]
        age = (t - stamps(scans[-1][0])[1]) / timedelta(minutes=1)
        estimate = predict(grids, CITY[0], az, age)
        if estimate:
            record["scores"] = {
                k: v["score"] for k, v in estimate["predictions"].items() if v
            }
            record["scores"]["open_only"] = 1 - estimate["cloud_fraction"]
            if all(estimate["predictions"].values()):
                record["scores"] = corrected(estimate)
    save(OUT / "goes" / f"{day}.json", record)
    print(day, len(scans), len(record["scores"]), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(score, day, args.fetch) for day in DAYS]
        for task in jobs:
            task.result()
