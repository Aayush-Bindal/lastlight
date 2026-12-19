"""Private Indian outing pilot. No model promotion and no API credentials."""

import argparse
import csv
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from statistics import mean

import numpy as np

from sunset_model.sky import SITES, sunset

from .common import LEAD, OUT, save

DIR = OUT / "india"
PANEL = ("patiala", "mumbai", "new-delhi")
MODELS = ("live", "candidate")
VOTES = ("worth", "ordinary", "blocked", "unsure")
KEYS = ["site", "day"]
HEADERS = {
    "predictions": KEYS
    + ["model", "version", "available_utc", "issued_utc", "recommend", "probability"],
    "ratings": KEYS + ["observer", "observed_utc", "verdict", "consent"],
    "station": KEYS
    + [
        "station",
        "distance_km",
        "observed_utc",
        "visibility_km",
        "cloud_pct",
        "forecast_issued_utc",
        "predicted_visibility_km",
        "predicted_cloud_pct",
    ],
}


def key(row):
    site, day = row["site"], date.fromisoformat(row["day"])
    if site not in PANEL:
        raise ValueError("Outside panel")
    return site, day


def utc(raw):
    t = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("A time offset is required")
    return t.astimezone(timezone.utc)


def schedule(first, n):
    return {
        (site, d): sunset(d, *SITES[site])[0]
        for i in range(n)
        for d in [first + timedelta(days=i)]
        for site in PANEL
    }


def setup(folder, events):
    folder.mkdir(parents=True, exist_ok=False)
    for name, fields in HEADERS.items():
        with (folder / (name + ".csv")).open("x", newline="") as stream:
            csv.writer(stream).writerow(fields)
    with (folder / "schedule.csv").open("x", newline="") as stream:
        w = csv.writer(stream)
        w.writerow(KEYS + ["sunset_ist", "decision_utc"])
        for (site, d), ss in events.items():
            w.writerow(
                [
                    site,
                    d,
                    ss.isoformat(),
                    (ss - LEAD).astimezone(timezone.utc).isoformat(),
                ]
            )


def read(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != HEADERS[name]:
            raise ValueError("Unknown schema for " + name)
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Malformed " + name)
            yield row


def predictions(rows, events):
    found = defaultdict(dict)
    versions = defaultdict(set)
    for r in rows:
        k = key(r)
        model = r["model"]
        if k not in events or model not in MODELS or model in found[k]:
            raise ValueError("Duplicate or unexpected prediction")
        cut = events[k] - LEAD
        if (
            not cut - timedelta(minutes=90)
            <= utc(r["available_utc"])
            <= utc(r["issued_utc"])
            <= cut
        ):
            raise ValueError("Stale, late or misordered inputs")
        if r["recommend"] not in ("yes", "no") or not r["version"].strip():
            raise ValueError("Missing decision or model version")
        versions[model].add(r["version"])
        if len(versions[model]) != 1:
            raise ValueError("Model changed in trial")
        p = float(r["probability"]) if r["probability"] else None
        if p is not None and not 0 <= p <= 1:
            raise ValueError("Provide only probabilities")
        found[k][model] = (r["recommend"] == "yes", p)
    return found


def ratings(rows, events):
    votes = defaultdict(dict)
    skipped = 0
    for r in rows:
        k = key(r)
        observer = r["observer"].strip()
        verdict = r["verdict"]
        if (
            k not in events
            or not observer
            or observer in votes[k]
            or verdict not in VOTES
            or r["consent"] != "yes"
        ):
            raise ValueError("Unexpected, duplicate or unconsented vote")
        if not events[k] <= utc(r["observed_utc"]) <= events[k] + timedelta(hours=6):
            raise ValueError("Outside observation window")
        votes[k][observer] = verdict
        skipped += verdict in ("unsure", "blocked")
    labels = {}
    for k, item in votes.items():
        valid = [v == "worth" for v in item.values() if v in ("worth", "ordinary")]
        if len(valid) >= 3 and mean(valid) != 0.5:
            labels[k] = mean(valid) > 0.5
    return labels, skipped


def metrics(rows, model):
    trips = [y for k, p, y in rows if p[model][0]]
    errors = [(p[model][1] - y) ** 2 for k, p, y in rows if p[model][1] is not None]
    return dict(
        recommendations=len(trips),
        hits=sum(trips),
        false_trips=len(trips) - sum(trips),
        misses=sum(y for _, _, y in rows) - sum(trips),
        precision=mean(trips) if trips else None,
        brier=mean(errors) if errors and len(errors) == len(rows) else None,
    )


def interval(rows, first):
    # Resample the same calendar weeks across cities and both methods.
    blocks = defaultdict(lambda: np.zeros(4))
    for (_, day), p, y in rows:
        block = blocks[(day - first).days // 7]
        for i, m in enumerate(MODELS):
            if p[m][0]:
                block[2 * i : 2 * i + 2] += [y, 1]
    if len(blocks) < 8:
        return None
    rng = np.random.default_rng(501)
    data = np.array([blocks[i] for i in sorted(blocks)])
    totals = data[rng.integers(len(data), size=(2000, len(data)))].sum(axis=1)
    a, b, c, d = totals.T
    ok = (b > 0) & (d > 0)
    if ok.mean() < 0.95:
        return None
    return np.quantile(c[ok] / d[ok] - a[ok] / b[ok], [0.025, 0.975]).tolist()


def assess(events, found, labels, skips):
    rows = [
        (k, found[k], labels[k])
        for k in events
        if k in labels and k in found and all(m in found[k] for m in MODELS)
    ]
    output = dict(
        scheduled=len(events),
        eligible_ratings=len(labels),
        skipped_votes=skips,
        matched=len(rows),
        missing={m: sum(m not in found.get(k, {}) for k in events) for m in MODELS},
        cities={},
    )
    reasons = []
    for site in (*PANEL, "all"):
        subset = [r for r in rows if site == "all" or r[0][0] == site]
        a, b = [metrics(subset, m) for m in MODELS]
        n = len(subset)
        diff = (
            None
            if None in (a["precision"], b["precision"])
            else b["precision"] - a["precision"]
        )
        output["cities"][site] = dict(n=n, live=a, candidate=b, improvement=diff)
        if n < 30 or min(a["recommendations"], b["recommendations"]) < 10:
            reasons.append(site + " too few matched trials or trips")
        if diff is None or diff < (0.05 if site == "all" else 0):
            reasons.append(site + " insufficient precision improvement")
        if abs(a["recommendations"] - b["recommendations"]) > 0.02 * n:
            reasons.append(site + " unequal recommendation rates")
        if b["misses"] > a["misses"]:
            reasons.append(site + " more missed evenings")
    ci = interval(rows, min(d for _, d in events))
    if ci is None or ci[0] <= 0:
        reasons.append("Uncertain paired improvement")
    if len(rows) < 0.8 * len(events):
        reasons.append("Insufficient complete coverage")
    output.update(
        interval95=ci,
        decision="hold" if reasons else "manual review only",
        reasons=reasons,
    )
    return output


def station_errors(rows, events):
    # Separate diagnostic pass. Never pass a station measurement into predictions.
    nearest = {}
    excluded = 0
    for r in rows:
        k = key(r)
        distance = float(r["distance_km"])
        if k not in events or not r["station"].strip() or not 0 <= distance < 10000:
            raise ValueError("Check station metadata")
        lag = abs((utc(r["observed_utc"]) - events[k]).total_seconds()) / 60
        if (
            distance > 50
            or lag > 90
            or utc(r["forecast_issued_utc"]) > events[k] - LEAD
        ):
            excluded += 1
            continue
        for name, limit in [("visibility_km", 1000), ("cloud_pct", 100)]:
            if not r[name] or not r["predicted_" + name]:
                continue
            actual, pred = float(r[name]), float(r["predicted_" + name])
            if not (0 <= actual <= limit and 0 <= pred <= limit):
                raise ValueError("Check measurement units")
            index = (k, name)
            # Prefer the closest time, then distance. Do not select by error.
            if index not in nearest or (lag, distance) < nearest[index][:2]:
                nearest[index] = (lag, distance, abs(actual - pred))
    out = {"out_of_scope": excluded}
    for name in ("visibility_km", "cloud_pct"):
        vals = [v for (_, field), v in nearest.items() if field == name]
        out[name] = dict(
            n=len(vals),
            mean_absolute_error=mean(v[2] for v in vals) if vals else None,
            mean_distance_km=mean(v[1] for v in vals) if vals else None,
            mean_lag_min=mean(v[0] for v in vals) if vals else None,
        )
    return out


def seals(folder, events, rows, now, record):
    """Record immutable-by-default local receipts. No remote time attestation."""
    grouped = defaultdict(list)
    for r in rows:
        grouped[key(r)].append(r)
    verified = set()
    for (site, day), group in grouped.items():
        if len(group) != 2:
            continue
        path = folder / f"{site}-{day}.seal"
        digest = sha256(
            json.dumps(sorted(group, key=lambda r: r["model"]), sort_keys=True).encode()
        ).hexdigest()
        latest = max(utc(r["issued_utc"]) for r in group)
        until = events[site, day] - LEAD
        if record and not path.exists() and latest <= now <= until:
            with path.open("x") as stream:
                stream.write(now.isoformat() + " " + digest)
        if path.exists():
            stamp, pinned = path.read_text().split()
            if pinned != digest or not latest <= utc(stamp) <= until:
                raise ValueError("Changed forecast or late seal")
            verified.add((site, day))
    return verified


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("first", type=date.fromisoformat)
    parser.add_argument("length", type=int, choices=range(1, 367), metavar="days")
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--seal", action="store_true")
    args = parser.parse_args()
    folder = DIR / f"{args.first}-{args.length}"
    events = schedule(args.first, args.length)
    if args.init:
        setup(folder, events)
    now = datetime.now(timezone.utc)
    inputs = list(read(folder, "predictions"))
    found = predictions(inputs, events)
    verified = seals(folder, events, inputs, now, args.seal)
    raw = list(read(folder, "ratings"))
    if any(utc(r["observed_utc"]) > now for r in raw):
        raise ValueError("Future observation")
    labels, skips = ratings(raw, events)
    labels = {k: y for k, y in labels.items() if k in verified}
    result = assess(events, found, labels, skips)
    result["sealed_pairs"] = len(verified)
    result["stations"] = station_errors(read(folder, "station"), events)
    save(folder / "report.json", result)
    print(folder, result["decision"], result["matched"], "matched of", len(events))


if __name__ == "__main__":
    main()
