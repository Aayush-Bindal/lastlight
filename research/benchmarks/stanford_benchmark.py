"""Compare frozen Saanjh rules against the Stanford city-day proxy. Offline only."""
from collections import defaultdict
from datetime import date, datetime, timedelta
import csv
import gzip
import json
import random
from statistics import mean

from benchmark import ranking
from sky import UTC
from .stanford_data import ROOT, batches, cache_path, geometry, grid, labels, validate
from twilight import OFFSETS, elevation, forecast, frame
from weather import at, parse

CUTOFF = date(2016, 4, 26)  # last 36 of 180 unique Stanford dates, across all cities
RULES = ("v05", "v04", "clear45", "less_cloud")


def load_city(plan):
    """Keep just one city in memory. Retain only requested hours when scoring."""
    lookup = {}
    for batch in plan:
        with gzip.open(cache_path(*batch), "rt", encoding="utf8") as stream:
            data = json.load(stream)
        _, start, end, points = batch
        validate(data, start, end, points)
        for point, part in zip(points, data):
            for day in range((end-start).days + 1):
                lookup[point, start + timedelta(days=day)] = part["hourly"]
    return lookup


def hours(lookup, point, stamp):
    cell = grid(point)
    result = {"time": []}
    for h in range((stamp-900)//3600, (stamp+600+3599)//3600 + 1):
        t = datetime.fromtimestamp(h * 3600, UTC)
        source = lookup[cell, t.date()]
        index = h - source["time"][0] // 3600
        if index < 0 or source["time"][index] != h * 3600:
            raise ValueError("Requested hour outside cached ERA5 window")
        for key, values in source.items():
            result.setdefault(key, []).append(values[index])
    return {"latitude": cell[0], "longitude": cell[1], "hourly": result}


def shadow(frames, weight):
    # In v0.5 each view = glow + clear * (1 - glow / visible).
    # Scaling just the second term commutes with view averaging, not phase maxima.
    scores = [f["glow"] + weight/.30 * (f["score"]-f["glow"]) for f in frames]
    return round(100*(.6*mean(scores) + .4*max(scores)), 1)


def score_evening(target, bearing, points, response):
    stamp = int(target.timestamp())
    phases = {m: parse(response, points, stamp+m*60, "era5") for m in OFFSETS}
    # parse validates both endpoints. Interpolating 100% with 100% occasionally
    # produces 100.00000000000001, which fails the strict fraction check.
    for cells in phases.values():
        for cell in cells:
            for layer in ("low", "mid", "high"):
                if 1 < cell[layer] < 1 + 1e-12:
                    cell[layer] = 1.
    data = dict(models={"era5": phases[0]}, points=points, aod=None,
                windows={"era5": {str(m): phases[m] for m in OFFSETS if m}})
    # Lead affects a training feature only. No as-issued forecast or live CAMS here.
    result = forecast(data, target, bearing, 0)
    frames = [frame(phases[m], elevation(points[0][0], bearing, m), None) for m in OFFSETS]
    if shadow(frames, .30) != result["index"]:
        raise ValueError("Shadow calculation differs from the frozen reference")
    total = at(response[0]["hourly"], "cloud_cover", stamp)
    return dict(v05=result["index"], v04=result["v04_index"],
                clear45=shadow(frames, .45), less_cloud=round(100-total, 1))


def score_all(events):
    plan = defaultdict(list)
    for batch in batches(events):
        plan[batch[0]].append(batch)
    rows = []
    for city, requests in plan.items():
        lookup = load_city(requests)
        for name, day in sorted(events):
            if name != city:
                continue
            target, bearing, points = geometry(city, day)
            response = [hours(lookup, p, int(target.timestamp())) for p in points]
            scores = score_evening(target, bearing, points, response)
            rows.append(dict(city=city, day=day, sunset=target.isoformat(),
                             label=events[city, day], **scores))
    if len(rows) != len(events):
        raise ValueError("Incomplete weather coverage")
    return rows


def stats(pairs):
    """Top 15% of city evenings, sharing any tied boundary score proportionally."""
    budget = .15 * len(pairs)
    cutoff = sorted((s for s, _ in pairs), reverse=True)[int(budget)]
    above = [y for s, y in pairs if s > cutoff]
    tied = [y for s, y in pairs if s == cutoff]
    hits = sum(above) + (budget-len(above))*mean(tied)
    positives = sum(y for _, y in pairs)
    return dict(auc=ranking(pairs), precision=hits/budget,
                recall=hits/positives if positives else None,
                below36_positive=sum(s < 36 and y == 1 for s, y in pairs),
                above65_negative=sum(s >= 65 and y == 0 for s, y in pairs))


def summarize(rows, rules=RULES):
    groups = defaultdict(list)
    for row in rows:
        groups[row["city"]].append(row)
    cities = {}
    for city, subset in groups.items():
        cities[city] = dict(n=len(subset), positives=sum(r["label"] for r in subset),
                            **{key: stats([(r[key], r["label"]) for r in subset]) for key in rules})
    macro = {}
    for rule in rules:
        summary = {}
        for metric in ("auc", "precision", "recall"):
            values = [v[rule][metric] for v in cities.values() if v[rule][metric] is not None]
            summary[metric] = round(mean(values), 5) if values else None
            summary[metric+"_cities"] = len(values)
        if rule != "less_cloud":
            for name in ("below36_positive", "above65_negative"):
                summary[name] = sum(v[rule][name] for v in cities.values())
        macro[rule] = summary
    return dict(n=len(rows), positives=sum(row["label"] for row in rows),
                dates=len({row["day"] for row in rows}), macro=macro, cities=cities)


def paired_blocks(rows, repeats=1000):
    """Exploratory uncertainty only. Resample the same weeks across cities and rules."""
    rng = random.Random(20260426)
    by_week = defaultdict(list)
    for row in rows:
        by_week[(row["day"]-CUTOFF).days//7].append(row)
    blocks = list(by_week.values())
    deltas = defaultdict(list)
    for _ in range(repeats):
        sample = [r for group in rng.choices(blocks, k=len(blocks)) for r in group]
        pair = summarize(sample, ("v05", "clear45"))["macro"]
        for metric in ("auc", "precision"):
            if pair["v05"][metric] is not None:
                deltas[metric].append(pair["clear45"][metric]-pair["v05"][metric])
    result = dict(blocks=len(blocks), draws=repeats)
    for key, values in deltas.items():
        values.sort()
        result[key] = [round(values[round(p*(len(values)-1))], 4) for p in (.025, .975)]
    return result


def main():
    rows = score_all(labels())
    later = [r for r in rows if r["day"] >= CUTOFF]
    report = dict(source="Stanford posting activity proxy / ERA5 reanalysis", cutoff=str(CUTOFF),
                  all_dates=summarize(rows), earlier=summarize([r for r in rows if r["day"] < CUTOFF]),
                  later=summarize(later), clear45_minus_v05=paired_blocks(later))
    with (ROOT / "scores.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (ROOT / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")
    for group in ("all_dates", "earlier", "later"):
        print(group, report[group]["n"], report[group]["positives"], report[group]["macro"])
    print("Weekly paired differences, exploratory", report["clear45_minus_v05"])


if __name__ == "__main__":
    main()
