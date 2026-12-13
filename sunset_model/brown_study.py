"""Brown Transient Attributes: offline, same-camera comparisons only."""
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
from statistics import mean
import tarfile
import time
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1] / "local-data" / "brown"
BASE = "http://transattr.cs.brown.edu/"
ANNOTATIONS_SHA = "d80ceb2c54fb278a61c864b992bf276543c7e5a71ebae2c95c94ac9346ee8a55"
VISUAL = ("glowing", "colorful", "clouds")


def annotations(fetch=False):
    path = ROOT / "annotations.tar"
    if not path.exists() and fetch:
        ROOT.mkdir(parents=True, exist_ok=True)
        with urlopen(BASE + "files/annotations.tar", timeout=60) as response:
            raw = response.read(4_000_000)
        if sha256(raw).hexdigest() != ANNOTATIONS_SHA:
            raise ValueError("Unexpected Brown archive")
        path.write_bytes(raw)
    if sha256(path.read_bytes()).hexdigest() != ANNOTATIONS_SHA:
        raise ValueError("Unexpected Brown archive")
    with tarfile.open(path, "r:") as archive:
        keys = archive.extractfile("annotations/attributes.txt").read().decode().splitlines()
        rows = {}
        for line in archive.extractfile("annotations/annotations.tsv"):
            name, *raw = line.decode().strip().split("\t")
            if not re.fullmatch(r"[0-9]{8}/([0-9_]+|thumbnail)\.jpg", name) or name in rows:
                raise ValueError(f"Unexpected image ID {name}")
            row = {}
            for key, value in zip(keys, raw, strict=True):
                score, votes = value.split(",")
                if int(votes) >= 5:
                    row[key] = float(score)
            rows[name] = row
    return rows


def select(rows):
    cameras = defaultdict(list)
    for name, row in rows.items():
        if row.get("sunrisesunset", 0) > .8 and "beautiful" in row and all(k in row for k in VISUAL):
            cameras[name.split("/")[0]].append(name)
    return cameras


def sample(cameras):
    # Two frames per camera selected without looking at which one is prettier.
    for camera, names in sorted(cameras.items()):
        if len(names) >= 2:
            yield camera, sorted(names, key=lambda n: sha256(n.encode()).digest())[:2]


def image_path(name):
    return ROOT / "images" / name


def fetch_sample(cameras):
    for i, (camera, names) in enumerate(sample(cameras), 1):
        for name in names:
            path = image_path(name)
            if path.exists() or path.with_suffix(".missing").exists():
                continue
            time.sleep(.55)
            try:
                with urlopen(BASE + "staticGUIs/data/exemplarImages/" + name, timeout=20) as response:
                    data = response.read(2_000_001)
                if not data.startswith(b"\xff\xd8\xff") or len(data) > 2_000_000:
                    raise ValueError("Unexpected image response")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            except HTTPError as exc:
                if exc.code != 404:
                    raise
                path.parent.mkdir(parents=True, exist_ok=True)
                path.with_suffix(".missing").touch()
                print("No preview for", name, flush=True)
        if i % 10 == 0:
            print("Camera pairs checked", i, flush=True)


def agreement(rows, cameras, keys):
    """Give each eligible viewpoint equal weight, with half credit for predictor ties."""
    rates = []
    count = 0
    for names in cameras.values():
        pairs = [(rows[a], rows[b]) for a, b in combinations(names, 2)
                 if rows[a]["beautiful"] != rows[b]["beautiful"]]
        if not pairs:
            continue
        count += len(pairs)
        rates.append({key: mean(.5 if a[key] == b[key] else
                                float((a[key] > b[key]) == (a["beautiful"] > b["beautiful"]))
                                for a, b in pairs) for key in keys})
    return dict(cameras=len(rates), pairs=count, agreement={
        key: round(mean(r[key] for r in rates), 4) for key in keys} if rates else {})


def pixel_pilot(rows, cameras):
    # Reuse the two colour measurements made on the device. No AVA votes or
    # competition photographs are imported. Skip missing or unreadable pairs.
    from PIL import Image
    from photo_references import colors
    measured = {}
    pairs = {}
    for camera, names in sample(cameras):
        for name in names:
            path = image_path(name)
            if not path.exists():
                continue
            with Image.open(path, formats=["JPEG"]) as image:
                if image.width * image.height > 12_000_000:
                    raise ValueError("Unexpected preview size")
                image.verify()
            metrics = colors(path)
            if metrics:
                measured[name] = dict(rows[name], warm_fraction=metrics[0], saturation=metrics[1])
        if all(n in measured for n in names):
            pairs[camera] = names
    return dict(previews=len(measured), complete_cameras=len(pairs),
                **agreement(measured, pairs, (*VISUAL, "warm_fraction", "saturation")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="download annotations and two previews per eligible camera")
    parser.add_argument("--pixels", action="store_true", help="analyse cached preview pairs using Pillow")
    args = parser.parse_args()
    rows = annotations(args.fetch)
    cameras = select(rows)
    if args.fetch:
        fetch_sample(cameras)
    result = dict(images=len(rows), cameras=len({n.split('/')[0] for n in rows}),
                  strong_with_beauty=sum(r.get('sunrisesunset', 0) > .8 and 'beautiful' in r for r in rows.values()),
                  common_images=sum(map(len, cameras.values())), eligible_cameras=len(cameras),
                  human_attributes=agreement(rows, cameras, VISUAL))
    if args.pixels:
        result["pixel_pilot"] = pixel_pilot(rows, cameras)
    (ROOT / "results.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(result)


if __name__ == "__main__":
    main()
