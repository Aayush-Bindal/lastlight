"""Extract only the named public crops and run the frozen photo models."""

import json
import sys
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from PIL import Image

from . import DAYS, OUT, REPORT_SHA, REV, ROOT

sys.path.insert(0, str(ROOT / "research/phase-2-images"))
from judge import ImageJudge


def extract():
    directory = OUT / "images"
    directory.mkdir(exist_ok=True, parents=True)
    prefix = f"project-sunshine-{REV}/reports/"
    images = []
    with ZipFile(OUT / "report.zip") as source:
        raw = source.read(prefix + "days.json")
        if sha256(raw).hexdigest() != REPORT_SHA:
            raise ValueError("Wrong report snapshot")
        rows = json.loads(raw)["days"]
        for day, row in zip(DAYS, rows, strict=True):
            filename = f"thumbs/cm4wide/{day}.jpg"
            if (
                row["date"] != str(day)
                or row["thumbnail"] != filename
                or row["camera"] != "cm4wide"
            ):
                raise ValueError("Unexpected day or camera")
            if source.getinfo(prefix + filename).file_size > 50000:
                raise ValueError("Unexpected size")
            data = source.read(prefix + filename)
            with Image.open(BytesIO(data), formats=["JPEG"]) as im:
                if im.size != (100, 100):
                    raise ValueError("Unexpected dimensions")
                im.load()
            (directory / f"{day}.jpg").write_bytes(data)
            images.append(data)
    (OUT / "report.json").write_bytes(raw)
    return images


if __name__ == "__main__":
    images = extract()
    print("Verified", len(images), "images,", len(set(images)), "distinct", flush=True)
    model = ImageJudge(references=True, standalone=True)
    scores = model.score(images)[
        [
            "photo_rating",
            "vision",
            "rank",
            "ridge",
            "bottom",
            "laion",
            "nima",
            "extrapolated",
            "warm",
            "sat",
        ]
    ]
    scores.insert(0, "day", list(map(str, DAYS)))
    scores["jpeg_sha256"] = [sha256(image).hexdigest() for image in images]
    scores.to_csv(OUT / "photos.csv", index=False)
    print(scores.describe().round(3))
