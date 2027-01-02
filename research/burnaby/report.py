"""Join frozen predictions to the published colour outcomes and matching JPEGs."""

import argparse
import json
from base64 import b64encode
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pandas as pd

from research.v0_7.camera_model import compare

from . import DAYS, OUT, REPORT_SHA, REV

CROPS = [
    "photo_rating",
    "vision",
    "rank",
    "ridge",
    "bottom",
    "laion",
    "nima",
    "warm",
    "sat",
]
GROUPS = {
    "Forecasts": "v05 snapshot_adjusted single_adjusted temporal_adjusted v07_original v07_change",
    "Weather providers": "ecmwf_ifs gfs_global icon_global v05",
    "Earlier versions": "legacy v02 v03 v04 v05 v05_reduced",
    "v0.6 · sunset": "snapshot_index snapshot_percentile snapshot_adjusted",
    "v0.6 · six-hour means": "single_index single_percentile single_adjusted temporal_index temporal_percentile temporal_adjusted",
    "v0.7 and controls": "v07_original v07_original_weather v07_change v07_change_weather open broken low_gap",
    "Satellite": "sat_local sat_static sat_motion sat_opposite sat_open_only sat_visible sat_visible_reverse",
    "Stanford models": "p1_cloud p1_local p1_logistic p1_gam p1_point p1_boost p1_rank",
    "Image judges": " ".join(CROPS),
    "Earlier NCAR study": "single_adjusted ncar_single temporal_adjusted ncar_temporal",
}
KEYS = list(dict.fromkeys(" ".join(GROUPS.values()).split()))


def validate(df):
    if list(df.day) != list(map(str, DAYS)):
        raise ValueError("Missing, reordered or duplicate day")


def observations():
    raw = (OUT / "report.json").read_bytes()
    if sha256(raw).hexdigest() != REPORT_SHA:
        raise ValueError("Changed report")
    return pd.DataFrame(
        [
            {
                "day": r["date"],
                "local_time": r["sunset_local"],
                "setup": " ".join(r["setup_ids"]),
                "colour": r["sky"]["label"],
                "reference": r["sky"]["score"],
                "warm_percent": r["sky"]["warm_sky_percent"],
            }
            for r in json.loads(raw)["days"]
        ]
    )


def joined(digest):
    path = OUT / "forecasts.csv"
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Changed predictions")
    df = pd.read_csv(path)
    validate(df)
    for table in (observations(), pd.read_csv(OUT / "photos.csv")):
        validate(table)
        df = df.merge(table, on="day", validate="one_to_one")
    images = []
    for r in df.itertuples():
        observed = datetime.fromisoformat(r.day + "T" + r.local_time + "-07:00")
        if abs(observed - datetime.fromisoformat(r.sunset)) > timedelta(
            minutes=5
        ) or observed - datetime.fromisoformat(r.cutoff) < timedelta(minutes=45):
            raise ValueError("Wrong local day or lead")
        image = (OUT / "images" / (r.day + ".jpg")).read_bytes()
        if sha256(image).hexdigest() != r.jpeg_sha256:
            raise ValueError("Wrong photo")
        images.append(b64encode(image).decode("ascii"))
    if (
        df.jpeg_sha256.duplicated().any()
        or df[CROPS + ["reference", "warm_percent"]].isna().any().any()
    ):
        raise ValueError("Missing reference or repeated image")
    return df, images


def metrics(df):
    results = []
    for name, rows in [("all", df), ("stable", df[df.setup == "cm4-window-4"])]:
        for k in KEYS:
            part = rows.dropna(subset=[k])
            stats = compare(part.reference, part[k])
            warm = compare(part.warm_percent, part[k])
            # Directly compare grey evenings with ones having at least some colour.
            binary = compare((part.colour != "grey").astype(int), part[k])
            results.append(
                dict(
                    period=name,
                    method=k,
                    days=len(part),
                    **stats,
                    warm_agreement=warm["agreement"],
                    warm_rho=warm["rho"],
                    colour_vs_grey=binary["agreement"],
                    colour_vs_grey_pairs=binary["pairs"],
                )
            )
    return pd.DataFrame(results)


def report(digest):
    df, images = joined(digest)
    first = ["day", "local_time", "setup", "colour", "reference", "warm_percent", *KEYS]
    df[first + [k for k in df if k not in first]].to_csv(
        OUT / "scores.csv", index=False
    )
    stats = metrics(df)
    stats.to_csv(OUT / "agreement.csv", index=False)
    gallery(OUT / "gallery.html", df, images, stats, GROUPS)
    print(len(df), "dates,", len(KEYS), "scores and controls")


def gallery(path, df, images, stats, groups):
    payload = {
        "groups": groups,
        "images": images,
        "revision": REV,
        "rows": json.loads(df.to_json(orient="records")),
        "metrics": json.loads(stats.to_json(orient="records")),
    }
    template = Path(__file__).with_name("gallery.html").read_text(encoding="utf-8")
    path.write_text(
        template.replace(
            "__PAYLOAD__", json.dumps(payload, allow_nan=False).replace("<", r"\u003c")
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("digest")
    report(parser.parse_args().digest)
