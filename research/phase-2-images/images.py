"""Brown Transient Attributes. No EXIF, filenames, weather or labels in pixel features."""

import json
import sys
import tarfile
from hashlib import file_digest, sha256
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT))
from research.benchmarks.brown_study import ROOT, annotations

TAR = ROOT / "unaligned_images.tar"
SIZE = 1_846_568_960
ARCHIVE_SHA = "3d7227521438b98c55cb9af8aa5f17580f3efc1cf37a2ee23778f84f86b6dffe"
OUT = PROJECT / "local-data/image-study"


def pixels(raw):
    with Image.open(BytesIO(raw), formats=["JPEG"]) as im:
        if im.width * im.height > 16_000_000 or min(im.size) < 32:
            raise ValueError("Unsupported image dimensions")
        im.draft("RGB", (160, 120))
        return (
            np.asarray(
                im.convert("RGB").resize((128, 96), Image.Resampling.BOX),
                dtype=np.float32,
            )
            / 255
        )


def region(x):
    r, g, b = x.transpose(2, 0, 1)
    hi, lo = x.max(2), x.min(2)
    sat = (hi - lo) / np.maximum(hi, 0.01)
    l = 0.299 * r + 0.587 * g + 0.114 * b
    out = {
        "sat": sat.mean(),
        "warm": ((r > b + 0.1) & (r > g) & (l > 0.25)).mean(),
        "pink": ((r > g + 0.08) & (b > g + 0.025) & (l > 0.25)).mean(),
        "gold": ((r > b + 0.12) & (g > b + 0.06) & (l > 0.4)).mean(),
        "blue": ((b > r + 0.1) & (l > 0.3)).mean(),
        "clipped": (lo > 0.96).mean(),
        "shadows": (hi < 0.12).mean(),
        "edges": np.abs(np.diff(l, axis=1)).mean(),
        "gradient": l[: len(l) // 2].mean() - l[len(l) // 2 :].mean(),
    }
    for key, field in [
        ("light", l),
        ("chroma", hi - lo),
        ("redblue", r - b),
        ("green", g - (r + b) / 2),
    ]:
        out[key] = field.mean()
        out[key + "_std"] = field.std()
        out[key + "_90"] = np.percentile(field, 90)
    return {k: float(v) for k, v in out.items()}


def describe(x):
    # Fixed crops omit borders where webcams often overlay clocks.
    top = region(x[6:42, 6:-6])
    bottom = region(x[54:90, 6:-6])
    return {**top, **{"bottom_" + k: v for k, v in bottom.items()}}


def extract():
    with TAR.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != ARCHIVE_SHA:
            raise ValueError("Unexpected Brown archive. Verify the source and download.")
    if TAR.stat().st_size != SIZE:
        raise ValueError("Incomplete unaligned_images.tar")
    labels = annotations()
    OUT.mkdir(exist_ok=True, parents=True)
    dest = OUT / "features.jsonl"
    # Read regular members in memory without writing archive paths to disk.
    seen = set()
    unique = set()
    with tarfile.open(TAR, "r:") as tar, dest.with_suffix(".tmp").open("w") as f:
        for m in tar:
            if not m.isfile() or not m.name.startswith("imageLD/"):
                continue
            name = m.name[len("imageLD/") :]
            if name not in labels:
                continue
            if name in seen or not 0 < m.size <= 12_000_000:
                raise ValueError(f"Unexpected member {name}")
            seen.add(name)
            if "beautiful" not in labels[name]:
                continue
            raw = tar.extractfile(m).read()
            x = pixels(raw)
            # Deduplicate visually identical tiny thumbnails even across cameras.
            small = x.reshape(12, 8, 16, 8, 3).mean((1, 3))
            digest = sha256((small * 63).round().astype("uint8").tobytes()).hexdigest()
            if digest in unique:
                continue
            unique.add(digest)
            f.write(
                json.dumps(
                    dict(name=name, fingerprint=digest, **describe(x)), allow_nan=False
                )
                + "\n"
            )
            if len(unique) % 500 == 0:
                print(len(unique), "unique frames", flush=True)
    match = {
        "labels": len(labels),
        "matched": len(seen),
        "unique_with_beauty": len(unique),
        "matched_with_beauty": sum("beautiful" in labels[n] for n in seen),
    }
    print(match, flush=True)
    if len(unique) < 1000:
        raise ValueError("Insufficient matching source images")
    dest.with_suffix(".tmp").replace(dest)
    (OUT / "coverage.json").write_text(json.dumps(match, indent=2))


if __name__ == "__main__":
    extract()
