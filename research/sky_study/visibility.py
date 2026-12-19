"""Post-hoc sensitivity test with one local foreground visibility factor."""

import json
from hashlib import sha256

from scipy.stats import spearmanr

from . import burnaby
from .common import OUT, SITES, save
from .evaluate import joined

BC = "3306ee04e82d1de7dddb4ff7e6c9f8d28ea0d3bd3704a4dbda5a1c2e9e9d4493"
BURN = "ba8e9b6c29bbfa72f5b6621772ac7100553403e191e3bb026e6ffe0afe418306"


def corrected(estimate):
    # Open fraction is only a coarse chance of a visible gap. Top heights
    # alone cannot establish whether an opaque cloud base blocks the view.
    gap = 1 - estimate["cloud_fraction"]
    scores = {k: v["score"] for k, v in estimate["predictions"].items()}
    return {
        **scores,
        "open_only": gap,
        "visible": gap * scores["motion"],
        "visible_reverse": gap * scores["opposite"],
    }


def write_predictions():
    rows = []
    for name, digest, site in [
        ("predictions.json", BC, None),
        ("burnaby-predictions.json", BURN, "burnaby"),
    ]:
        raw = (OUT / name).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Unexpected parent forecast")
        data = json.loads(raw)
        for row in data if site else data["events"]:
            est = row["estimate"]
            if est and all(est["predictions"].values()):
                rows.append(
                    dict(
                        site=site or row["site"], day=row["day"], scores=corrected(est)
                    )
                )
    save(OUT / "visibility.json", rows)
    return rows


def evaluate():
    rows = write_predictions()
    _, pairs = joined(BC)
    outcomes = {(o["site"], o["day"]): o["change"] for o, _ in pairs}
    burnaby.evaluate(BURN)
    burn = json.loads((OUT / "burnaby-results.json").read_bytes())
    outcomes.update({("burnaby", r["day"]): r["warm"] for r in burn["rows"]})
    report = {}
    for site in (*SITES, "burnaby"):
        samples = [
            (r["scores"], outcomes[site, r["day"]])
            for r in rows
            if r["site"] == site and (site, r["day"]) in outcomes
        ]
        y = [v for _, v in samples]

        def rho(k):
            x = [s[k] for s, _ in samples]
            return (
                round(float(spearmanr(x, y).statistic), 3) if len(set(x)) > 1 else None
            )

        report[site] = {
            "n": len(y),
            "rho": {k: rho(k) for k in samples[0][0]},
            "zero_visible": sum(s["visible"] == 0 for s, _ in samples),
        }
    save(OUT / "visibility-results.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    evaluate()
