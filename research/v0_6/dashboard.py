"""Build the local comparison page with only aggregate, held-out measurements."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "local-data/saanjh-0.6"
SCALES = ("v05", "single", "saanjh")


def data():
    temporal = json.loads((ROOT / "temporal.json").read_text())
    single = json.loads((ROOT / "metrics.json").read_text())
    single["transfer"] = json.loads((ROOT / "transfer.json").read_text())
    panels = {}
    for protocol in ("future", "cities", "transfer"):
        report = temporal[protocol]
        with (ROOT / f"temporal-{protocol}.csv").open() as stream:
            pairs = list(csv.DictReader(stream))
        n = len(pairs)
        positives = sum(int(float(r["good"])) for r in pairs)
        if n != report["rows"] or positives != report["positives"]:
            raise ValueError("Inconsistent evaluation report")
        screens = {}
        for k in SCALES:
            screens[k] = []
            for threshold in range(101):
                chosen = [r for r in pairs if float(r[k]) >= threshold / 100]
                hits = sum(int(float(r["good"])) for r in chosen)
                screens[k].append([hits, len(chosen) - hits, positives - hits])
        scores = {k: report["methods"][k] for k in ("v05", "boost", "rank", "saanjh")}
        scores["single"] = single[protocol]["methods"]["saanjh"]
        panels[protocol] = {
            "screens": screens,
            "scores": scores,
            "n": n,
            "positives": positives,
        }
    return panels


if __name__ == "__main__":
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf8")
    payload = json.dumps(data(), allow_nan=False).replace("<", r"\u003c")
    (ROOT / "comparison.html").write_text(
        template.replace("/*RESULTS*/null", payload), encoding="utf8"
    )
