"""Extract normalized CLIP image features for the exact Brown evaluation cohort."""

import json
import tarfile
from hashlib import file_digest
from io import BytesIO

import numpy as np
from images import ARCHIVE_SHA, OUT, TAR
from PIL import Image
from sklearn.linear_model import Ridge

ENCODER = OUT / "clip-b32.onnx"
ENCODER_SHA = "fd6e1402a588279d1723c7534d4bcba5bc0b14b47dfab0e46f8c47b8270d7d40"
CACHE = OUT / "clip-b32.npz"
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)


def verify(path, expected):
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Unexpected contents in {path.name}")


def crop_rgb(raw):
    with Image.open(BytesIO(raw), formats=["JPEG"]) as image:
        if image.width * image.height > 16_000_000 or min(image.size) < 32:
            raise ValueError("Unsupported image dimensions")
        # Trim typical timestamp borders while retaining the horizon and sky.
        w, h = image.size
        box = (w // 20, h // 20, w - w // 20, h - h // 20)
        resized = image.convert("RGB").resize((224, 224), Image.Resampling.BICUBIC, box)
        return np.asarray(resized, dtype=np.float32) / 255


def prepare(raw):
    return ((crop_rgb(raw) - MEAN) / STD).transpose(2, 0, 1)


class Encoder:
    def __init__(self):
        import onnxruntime as ort

        verify(ENCODER, ENCODER_SHA)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 6
        self.session = ort.InferenceSession(
            str(ENCODER), opts, providers=["CPUExecutionProvider"]
        )

    def encode(self, frames):
        inputs = np.ascontiguousarray([prepare(raw) for raw in frames])
        (vectors,) = self.session.run(["image_embeds"], {"pixel_values": inputs})
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or (norms == 0).any():
            raise ValueError("Invalid image embedding")
        return vectors / norms


def embeddings(names):
    """Realign archive-order pixels to the camera-sorted training rows."""
    with np.load(CACHE, allow_pickle=False) as cache:
        order = {name: i for i, name in enumerate(cache["names"])}
        features = cache["features"]
        if (
            cache["encoder"].item() != ENCODER_SHA
            or set(names) != order.keys()
            or len(cache["names"]) != len(order)
            or features.shape != (len(order), 512)
            or len(names) != len(order)
        ):
            raise ValueError("Stale or incomplete CLIP cache. Run vision.py again.")
        if not np.allclose(np.linalg.norm(features, axis=1), 1, atol=1e-5):
            raise ValueError("Expected normalized CLIP features")
        return features[[order[name] for name in names]]


def fit_ranker(rows, features):
    """Fit within-camera differences. The fitted score requires only one image."""
    x = features.astype(np.float64, copy=True)
    y = rows.beauty.to_numpy(dtype=float, copy=True)
    weights = 1 + 6 * rows.twilight.fillna(0).to_numpy() ** 2
    # Center by camera using training examples only. This is equivalent to
    # squared loss on within-camera pair differences with product weights.
    for indices in rows.groupby("camera").indices.values():
        w = weights[indices]
        x[indices] -= np.average(x[indices], axis=0, weights=w)
        y[indices] -= np.average(y[indices], weights=w)
    model = Ridge(alpha=3, fit_intercept=False)
    return model.fit(x, y, sample_weight=weights / weights.mean())


def extract():
    encoder = Encoder()
    verify(TAR, ARCHIVE_SHA)
    with (OUT / "features.jsonl").open() as stream:
        cohort = {json.loads(line)["name"] for line in stream}
    names, batches, frames = [], [], []
    with tarfile.open(TAR, "r:") as archive:
        for member in archive:
            name = member.name.removeprefix("imageLD/")
            if not member.isfile() or name not in cohort:
                continue
            frames.append(archive.extractfile(member).read())
            names.append(name)
            if len(frames) == 32 or len(names) == len(cohort):
                batches.append(encoder.encode(frames))
                frames.clear()
                if len(names) % 512 == 0:
                    print(len(names), "images encoded", flush=True)
    if set(names) != cohort or len(names) != len(cohort):
        raise ValueError("Brown image cohort mismatch")
    temp = CACHE.with_suffix(".tmp.npz")
    np.savez(temp, names=names, features=np.vstack(batches), encoder=ENCODER_SHA)
    temp.replace(CACHE)
    print(len(names), "embeddings saved")


if __name__ == "__main__":
    extract()
