"""Download GOES-18 cloud heights and masks only with explicit --fetch."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from threading import local
from xml.etree import ElementTree

import h5py
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .common import OUT, days, decision, save

BASE = "https://s3.us-east-1.amazonaws.com/noaa-goes18/"
ROOT = OUT / "goes18"
BUFFER = timedelta(minutes=5)
PRODUCTS = ("ACHAC", "ACMC")
THREAD = local()


def get(suffix):
    if not hasattr(THREAD, "http"):
        THREAD.http = requests.Session()
        THREAD.http.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=3,
                    backoff_factor=0.6,
                    status_forcelist=(429, 500, 502, 503, 504),
                )
            ),
        )
    for _ in range(4):
        r = THREAD.http.get(BASE + suffix, timeout=(10, 45))
        if r.status_code != 404 or b"NoSuchBucket" not in r.content:
            break
        THREAD.http.close()
    r.raise_for_status()
    return r.content


def stamps(key):
    times = re.search(r"_G18_s(\d{14})_e(\d{14})_c(\d{14})\.nc$", key)
    if not times:
        raise ValueError(key)
    return tuple(
        datetime.strptime(s, "%Y%j%H%M%S%f").replace(tzinfo=timezone.utc)
        for s in times.groups()
    )


def listing(product, dt, fetch):
    prefix = f"ABI-L2-{product}/{dt:%Y/%j/%H}/"
    path = ROOT / prefix / "listing.json"
    if not path.exists():
        if not fetch:
            raise FileNotFoundError(path)
        xml = ElementTree.fromstring(get("?list-type=2&prefix=" + prefix))
        keys = [k.text for k in xml.findall(".//{*}Key") if k.text.endswith(".nc")]
        save(path, keys)
    keys = json.loads(path.read_text())
    for k in keys:
        if (
            not k.startswith(prefix + "OR_ABI-L2-" + product + "-")
            or Path(k).parent != Path(prefix)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+", Path(k).name)
        ):
            raise ValueError(k)
    return keys


def eligible(keys, cutoff):
    # Use only a generation that actually existed by the cutoff, even if reprocessed.
    chosen = {}
    for key in sorted(keys):
        start, end, created = stamps(key)
        if start <= end <= created <= cutoff - BUFFER and cutoff - start <= timedelta(
            minutes=50
        ):
            chosen[start.replace(second=0, microsecond=0)] = key
    return chosen


def choose(series):
    common = sorted(set.intersection(*(set(k) for k in series)))
    for t in reversed(common):
        slots = [t - timedelta(minutes=i) for i in (20, 10, 0)]
        if all(s in common for s in slots):
            return [[p[s] for p in series] for s in slots]
    return []


def verify(path, cutoff):
    with h5py.File(path) as f:
        t = [
            datetime.fromisoformat(f.attrs[n].decode().replace("Z", "+00:00"))
            for n in ("time_coverage_start", "time_coverage_end", "date_created")
        ]
        if not (t[0] <= t[1] <= t[2] <= cutoff - BUFFER):
            raise ValueError("Late scan")
        if any(abs((a - b).total_seconds()) > 1 for a, b in zip(t, stamps(path.name))):
            raise ValueError("Time mismatch")
    return sha256(path.read_bytes()).hexdigest()


def collect(day, fetch, cutoff=None):
    if cutoff is None:
        cutoff = decision(day)
    series = []
    for product in PRODUCTS:
        keys = listing(product, cutoff, fetch)
        if cutoff.minute < 50:
            keys += listing(product, cutoff - timedelta(hours=1), fetch)
        series.append(eligible(keys, cutoff))
    scans = choose(series)
    hashes = {}
    for pair in scans:
        for key in pair:
            path = ROOT / key
            if not path.exists():
                if not fetch:
                    raise FileNotFoundError(key)
                raw = get(key)
                if not raw.startswith(b"\x89HDF"):
                    raise ValueError("Invalid NetCDF")
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(raw)
                tmp.replace(path)
            hashes[key] = verify(path, cutoff)
    return dict(day=str(day), cutoff=cutoff.isoformat(), scans=scans, sha256=hashes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    args = ap.parse_args()
    with ThreadPoolExecutor(5) as pool:
        jobs = {d: pool.submit(collect, d, args.fetch) for d in days()}
        rows = []
        for d, job in jobs.items():
            try:
                row = job.result()
                print(d, len(row["scans"]), flush=True)
                rows.append(row)
            except Exception as e:
                print(d, type(e).__name__, str(e)[:150], flush=True)
    if len(rows) != len(jobs):
        raise SystemExit("Incomplete archive. Retry with --fetch.")
    save(OUT / "manifest.json", rows)


if __name__ == "__main__":
    main()
