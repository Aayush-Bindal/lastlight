"""Local blinded sessions. Never send frames, forecasts or answers over a network."""

import json
import random
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from statistics import mean, median
from uuid import UUID

import pandas as pd
from cameras import OUT, SITES
from pair import SCOUT, agreement, sequences


def groups():
    rng = random.Random(17)
    sites = defaultdict(list)
    for site, day, frames in sequences():
        if frames and day != SCOUT:
            sites[site].append(day)
    packs = [[] for _ in range(5)]
    lookup = {}
    for site in SITES:
        rng.shuffle(sites[site])
        for i, day in enumerate(sites[site]):
            key = site + "/" + day
            records = json.loads((OUT / key / "frames.json").read_text())
            code = sha256(key.encode()).hexdigest()[:12]
            lookup[code] = (site, day)
            packs[i % 5].append(
                {"code": code, "paths": [key + "/" + r["id"] + ".jpg" for r in records]}
            )
    for pack in packs:
        rng.shuffle(pack)
    return packs, lookup


def read_votes(raw, packs):
    payload = json.loads(raw)
    session = UUID(payload["session"])
    answers = payload["answers"]
    codes = [r["code"] for r in answers]
    if codes not in [[trial["code"] for trial in pack] for pack in packs if pack]:
        raise ValueError("Unknown or incomplete session")
    for answer in answers:
        score = answer["rating"]
        if score is not None and (type(score) is not int or not 1 <= score <= 5):
            raise ValueError("Invalid rating")
    return session, {r["code"]: r["rating"] for r in answers if r["rating"] is not None}


def reviewer_agreement(votes):
    """Weight evenings equally even if some have more reviewers."""
    rates = [
        mean((a >= 4) == (b >= 4) for a, b in combinations(values, 2))
        for values in votes.values()
        if len(values) >= 3
    ]
    return {
        "eligible_evenings": len(rates),
        "worth_it_agreement": mean(rates) if rates else None,
    }


def main():
    packs, lookup = groups()
    html = Path(__file__).with_name("review.html").read_text(encoding="utf8")
    for i, pack in enumerate(packs, 1):
        if pack:
            payload = json.dumps(pack).replace("<", r"\u003c")
            (OUT / f"review-{i}.html").write_text(
                html.replace("/*TRIALS*/[]", payload), encoding="utf8"
            )
    folder = OUT / "votes"
    folder.mkdir(exist_ok=True)
    votes = defaultdict(list)
    seen = set()
    for file in sorted(folder.glob("*.json")):
        session, answers = read_votes(file.read_text(), packs)
        if session in seen:
            raise ValueError("Duplicate session. Keep only the final export.")
        seen.add(session)
        for key, rating in answers.items():
            votes[lookup[key]].append(rating)
    print("Pack sizes", list(map(len, packs)), "rated evenings", len(votes))
    data = pd.read_csv(OUT / "pairs.csv")
    data["human"] = [
        median(v) if len(v := votes[s, d]) >= 3 else None
        for s, d in zip(data.site, data.day)
    ]
    valid = data.dropna(subset=["human"])
    result = {"reviewers": reviewer_agreement(votes)}
    for site, part in valid.groupby("site"):
        # Add the frozen judge to the same human comparison as the weather methods.
        predictors = ["local", "toward", "away", "rank", "median"]
        predictors.extend(k for k in ("original", "laion", "nima") if k in part)
        result[site] = agreement(part, "human", predictors)
    (OUT / "human.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    print("At least three ratings", len(valid), result)


if __name__ == "__main__":
    main()
