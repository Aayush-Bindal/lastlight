"""Frozen LAION V1 and NIMA MobileNet references for the Brown and NPS studies."""

import tarfile
from zipfile import ZipFile

import numpy as np
import pandas as pd
from images import ARCHIVE_SHA, OUT, TAR
from vision import crop_rgb, verify

LAION = OUT / "laion.pth"
LAION_SHA = "c7b14cead230694acc7b9447974d3cad78003c72da032e402a303b6c2429e85f"
NIMA = OUT / "nima.onnx"
NIMA_SHA = "c58b0c39b5b8f752b1b0ebf10e07e48406780ce3bf9d4647f8c43898748fe69c"
NIMA_CACHE = OUT / "nima.csv"


def laion_scores(vectors):
    verify(LAION, LAION_SHA)
    # Read the two pinned float arrays directly, without loading pickled objects.
    with ZipFile(LAION) as weights:
        kernel = np.frombuffer(weights.read("archive/data/0"), dtype="<f4")
        bias = np.frombuffer(weights.read("archive/data/1"), dtype="<f4").item()
    return vectors @ kernel + bias


class Nima:
    def __init__(self):
        import onnxruntime as ort

        verify(NIMA, NIMA_SHA)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(NIMA), opts, providers=["CPUExecutionProvider"]
        )

    def score(self, raw):
        # Keras MobileNet expects RGB scaled to [-1, 1].
        frame = crop_rgb(raw)[None] * 2 - 1
        distribution = self.session.run(["dense"], {"input": frame})[0][0]
        if (
            distribution.shape != (10,)
            or (distribution < 0).any()
            or not np.isclose(distribution.sum(), 1)
        ):
            raise ValueError("Invalid NIMA rating distribution")
        return float(distribution @ np.arange(1, 11))


def extract():
    from judge import load_data

    cohort = set(load_data().name)
    verify(TAR, ARCHIVE_SHA)
    model = Nima()
    scores = {}
    with tarfile.open(TAR, "r:") as archive:
        for member in archive:
            name = member.name.removeprefix("imageLD/")
            if member.isfile() and name in cohort:
                scores[name] = model.score(archive.extractfile(member).read())
                if len(scores) % 1000 == 0:
                    print(len(scores), "NIMA scores", flush=True)
    if scores.keys() != cohort:
        raise ValueError("Incomplete NIMA cohort")
    temp = NIMA_CACHE.with_suffix(".tmp")
    pd.Series(scores, name="nima").to_csv(temp, index_label="name")
    temp.replace(NIMA_CACHE)


if __name__ == "__main__":
    extract()
