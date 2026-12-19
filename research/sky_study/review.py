"""Generate local blinded packs and evaluate consented, completed sessions."""

import base64
import csv
import json
import random
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from itertools import combinations
from pathlib import Path
from statistics import mean, median
from uuid import UUID

from PIL import Image

from .common import DATA, OUT, save

ROOT = DATA / "camera-study"
DEST = OUT / "review"
N_PACKS = 5
SCOUT = "2016-05-18"


def code(key):
    return sha256(("sky-v1:" + key).encode()).hexdigest()[:16]


def frame(raw):
    with Image.open(BytesIO(raw), formats=["JPEG"]) as source:
        # Remove the borders used by many cameras to show timestamps.
        im = source.convert("RGB")
        w, h = im.size
        im = im.crop((w // 20, h // 14, w - w // 20, h - h // 14))
        im.thumbnail((900, 630))
        out = BytesIO()
        im.save(out, format="JPEG", quality=90)
        return base64.b64encode(out.getvalue()).decode()


def packs():
    rng = random.Random(715)
    all_packs = [[] for _ in range(N_PACKS)]
    keys = {}
    fingerprints = set()
    for site in ("yose", "seki"):
        items = []
        for path in sorted((ROOT / site).glob("*/frames.json")):
            day = path.parent.name
            if day == SCOUT:
                continue
            frames = json.loads(path.read_bytes())
            if [r["offset"] for r in frames] != [-15, 0, 15]:
                continue
            images = []
            for r in frames:
                blob = (path.parent / (str(UUID(r["id"])) + ".jpg")).read_bytes()
                digest = sha256(blob).hexdigest()
                if digest != r["sha256"] or digest in fingerprints:
                    raise ValueError("Changed or repeated frame")
                fingerprints.add(digest)
                images.append(frame(blob))
            ref = code(site + day + "".join(r["sha256"] for r in frames))
            keys[ref] = (site, day)
            items.append(dict(id=ref, images=images))
        rng.shuffle(items)
        for i, item in enumerate(items):
            all_packs[i % N_PACKS].append(item)
    if len(keys) != 57:
        raise ValueError("Reproduce the 57 eligible NPS evenings first")
    for p in all_packs:
        rng.shuffle(p)
        # Use an independent presentation ID for the repeat. Never count it twice.
        p.insert(len(p) - 1, dict(id=code(p[0]["id"]), images=p[0]["images"]))
    return all_packs, keys


def parse(payload, layouts):
    session = UUID(payload["session"])
    if (
        payload.get("consent") is not True
        or payload.get("study") != "sky-v1"
        or session.version != 4
    ):
        raise ValueError("Unsupported session or missing consent")
    answers = payload["answers"]
    if [a["id"] for a in answers] not in layouts:
        raise ValueError("Unknown or incomplete pack")
    for a in answers:
        if a["vote"] not in ("pretty", "ordinary", "skip"):
            raise ValueError("Invalid choice")
        if type(a["peak"]) is not int or a["peak"] not in (-15, 0, 15):
            raise ValueError("Invalid peak")
    x, y = answers[0]["vote"], answers[-2]["vote"]
    return session, answers[:-2] + answers[-1:], None if "skip" in (x, y) else x == y


def summary(inputs, layouts, keys, models):
    sessions = set()
    votes = defaultdict(list)
    repeats = []
    skips = 0
    for payload in inputs:
        session, answers, repeat = parse(payload, layouts)
        if session in sessions:
            raise ValueError("Duplicate session")
        sessions.add(session)
        if repeat is not None:
            repeats.append(repeat)
        for a in answers:
            if a["vote"] == "skip":
                skips += 1
            else:
                votes[keys[a["id"]]].append(a["vote"] == "pretty")
    eligible = {k: values for k, values in votes.items() if len(values) >= 3}
    agreement = [
        mean(a == b for a, b in combinations(values, 2)) for values in eligible.values()
    ]
    verdict = {
        k: median(values) for k, values in eligible.items() if mean(values) != 0.5
    }
    pairs = [
        (a, b)
        for a, b in combinations(verdict, 2)
        if a[0] == b[0] and verdict[a] != verdict[b]
    ]

    def rate(k):
        if not pairs:
            return None
        margins = [
            (verdict[a] - verdict[b]) * (float(models[a][k]) - float(models[b][k]))
            for a, b in pairs
        ]
        return mean((v > 0) + 0.5 * (v == 0) for v in margins)

    return dict(
        sessions=len(sessions),
        skips=skips,
        usable_repeats=len(repeats),
        repeat_agreement=mean(repeats) if repeats else None,
        eligible=len(eligible),
        ties=len(eligible) - len(verdict),
        reviewer_agreement=mean(agreement) if agreement else None,
        opposite_verdict_pairs=len(pairs),
        pair_agreement={
            k: rate(k)
            for k in ("local", "toward", "away", "rank", "median", "laion", "nima")
        },
    )


def main():
    batches, keys = packs()
    folder = DEST / "votes"
    folder.mkdir(exist_ok=True, parents=True)
    template = Path(__file__).with_name("review.html").read_text(encoding="utf8")
    for i, items in enumerate(batches, 1):
        (DEST / f"pack-{i}.html").write_text(
            template.replace("PACK_DATA", json.dumps(items)), encoding="utf8"
        )
    with (ROOT / "pairs.csv").open() as f:
        models = {(r["site"], r["day"]): r for r in csv.DictReader(f)}
    if set(keys.values()) != set(models):
        raise ValueError("Missing forecasts or extra days")
    results = summary(
        [json.loads(p.read_bytes()) for p in folder.glob("*.json")],
        [[r["id"] for r in p] for p in batches],
        keys,
        models,
    )
    save(DEST / "results.json", results)
    print(len(keys), "evenings", results)


if __name__ == "__main__":
    main()
