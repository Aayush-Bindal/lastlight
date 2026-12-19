"""Phase 1. Observed camera colour shifts and negative controls, without forecasts."""

import csv
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from itertools import combinations
from statistics import mean, median
from zoneinfo import ZoneInfo

from scipy.stats import spearmanr

from .common import DATA, OUT, event, save

CAMS = {
    "white_rock": ("4MK3E9EWDSY", "LENLyDDEtUM", "IRIAXc0iT9A"),
    "whistler": ("IEhDUXECe_k", "JVQaZtahjwg"),
}
PACIFIC = ZoneInfo("America/Vancouver")
RAW = DATA / "skypixel-audit/skypixel/images"


def observations(records):
    points = {}
    for r in records:
        if "source" in r:
            raise ValueError("Only original output.json observations allowed")
        m = re.search(r"(\d{8}_\d{4})\.(?:jpg|png)$", r["file"])
        if not m:
            raise ValueError("Missing filename timestamp")
        t = datetime.strptime(m[1], "%Y%m%d_%H%M")
        rgb = tuple(r["average"][c] for c in "rgb")
        if t in points or not all(type(x) is int and 0 <= x <= 255 for x in rgb):
            raise ValueError("Ambiguous observation")
        points[t] = rgb
    return points


def window(points, center):
    series = []
    for i in range(-30, 31, 5):
        for delta in (0, 1, -1, 2, -2):
            key = center + timedelta(minutes=i + delta)
            if key in points:
                series.append((i, points[key]))
                break
        else:
            if i == 0:
                return None
    if len(series) < 11 or len({rgb for _, rgb in series}) < 5:
        return None
    ratios = [((r - b) / (40 + r + b), i) for i, (r, g, b) in series]
    return dict(
        peak_min=max(ratios)[1],
        ratio=mean(sorted(x for x, _ in ratios)[-3:]),
        fixed=sum(sorted(max(0, r - b) for _, (r, g, b) in series)[-3:]),
        brightness=mean(sum(rgb) / 765 for _, rgb in series),
        saturation=mean((max(rgb) - min(rgb)) / max(1, max(rgb)) for _, rgb in series),
    )


def camera(site, cam):
    points = observations(json.loads((RAW / cam / "output.json").read_bytes()))
    values = {}
    for day in sorted({t.date() for t in points}):
        center = event(site, day)[0].astimezone(PACIFIC).replace(tzinfo=None, second=0)
        a, b, c = [window(points, center - timedelta(minutes=i)) for i in (0, 90, 180)]
        if a and b:
            values[day] = {
                **a,
                "change": a["ratio"] - b["ratio"],
                "earlier": b["ratio"] - c["ratio"] if c else None,
            }
    return values


def compare(a, b):
    week = timedelta(days=7)
    dates = sorted(
        d
        for d in a.keys() & b.keys()
        if d + week in b and a[d]["earlier"] is not None and b[d]["earlier"] is not None
    )

    def corr(k, offset=timedelta()):
        return round(
            float(
                spearmanr(
                    [a[d][k] for d in dates], [b[d + offset][k] for d in dates]
                ).statistic
            ),
            3,
        )

    return dict(
        n=len(dates),
        shifted=corr("change", week),
        **{
            k: corr(k)
            for k in ("fixed", "change", "earlier", "brightness", "saturation")
        },
    )


def brown():
    # Frozen out-of-camera predictions made by the existing image study.
    groups = defaultdict(list)
    with (DATA / "image-study/held-out.csv").open() as f:
        for row in csv.DictReader(f):
            if float(row["twilight"] or 0) > 0.8:
                groups[row["camera"]].append(row)
    pairs = [
        (x, y)
        for g in groups.values()
        for x, y in combinations(g, 2)
        if x["beauty"] != y["beauty"]
    ]

    def agreement(k):
        margins = [
            (float(x[k]) - float(y[k])) * (float(x["beauty"]) - float(y["beauty"]))
            for x, y in pairs
        ]
        return round(mean((v > 0) + 0.5 * (v == 0) for v in margins), 4)

    return dict(
        images=sum(map(len, groups.values())),
        pairs=len(pairs),
        **{k: agreement(k) for k in ("warm", "sat", "vision", "nima", "laion")},
    )


def main():
    evidence = {}
    labels = []
    for site, cams in CAMS.items():
        series = [camera(site, c) for c in cams]
        matched = sorted(set.intersection(*(set(v) for v in series)))
        evidence[site] = {
            "days": len(matched),
            "controls": [compare(x, y) for x, y in combinations(series, 2)],
        }
        for d in matched:
            fields = {
                k: median(v[d][k] for v in series)
                for k in ("change", "fixed", "peak_min", "brightness", "saturation")
            }
            labels.append(dict(site=site, day=d.isoformat(), **fields))
    if (DATA / "image-study/held-out.csv").is_file():
        evidence["brown"] = brown()
    save(OUT / "camera-targets.json", labels)
    save(OUT / "camera-summary.json", evidence)
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
