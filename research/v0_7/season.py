"""External check of frozen US scores against Canada and California proxies."""

import argparse
from datetime import date
from hashlib import sha256

import numpy as np
import pandas as pd

from research.sky_study.common import save

from . import camera_model as camera
from .adjust import compare, learn, realized
from .fetch import DATA, DAYS, EXTERNAL, SEASON, WINTER, path
from .high_scores import previous, read_mapping, report
from .oof import CACHE
from .outcomes import EXTRA, VIEWS, changes, outcome

FROZEN = CACHE / "season.json"
NAMES = ("single", "temporal")
CUTOFF = "2016-05-01"


def forecast_frame(frame, mappings):
    for variant in NAMES:
        if not (frame.day > mappings[variant]["through"]).all():
            raise ValueError("Date overlaps calibration")
        scores = compare(mappings[variant], frame[variant])
        frame = frame.join(scores.add_prefix(variant + "_"))
    return frame


def freeze(digest, allow_missing=False):
    frozen = read_mapping(digest)
    missing = [d for d in SEASON if not all(path(d, h).exists() for h in (12, 18))]
    if missing and (not allow_missing or len(missing) > 0.05 * len(SEASON)):
        raise ValueError(f"Check missing daily grids ({len(missing)} dates)")
    days = [d for d in SEASON if d not in missing]
    keys = [(s, d) for d in days for s in VIEWS] + [("burnaby", d) for d in EXTERNAL]
    frames = [camera.inputs(keys[i : i + 250]) for i in range(0, len(keys), 250)]
    forecasts = forecast_frame(
        pd.concat(frames, ignore_index=True)[["site", "day", *NAMES]], frozen
    )
    # The pilot's v0.6 models were fitted strictly before the first May observation.
    # Use only historical expanding-window predictions available by that same cutoff.
    pilot = pd.read_csv(DATA / "saanjh-0.6/camera-weather.csv").rename(
        columns={"saanjh": "single"}
    )
    if not (pilot.day >= CUTOFF).all():
        raise ValueError("Unexpected pilot period")
    early = {
        name: learn(previous(name, "future").query("day < @CUTOFF")) for name in NAMES
    }
    pilot = forecast_frame(pilot[["site", "day", *NAMES]], early)
    save(
        FROZEN,
        {
            "mapping": digest,
            "missing": list(map(str, missing)),
            "canada": forecasts.to_dict("records"),
            "parks": pilot.to_dict("records"),
        },
    )
    print(
        "Forecasts",
        len(forecasts),
        "parks",
        len(pilot),
        "missing",
        list(map(str, missing)),
    )
    print("Evaluate", sha256(FROZEN.read_bytes()).hexdigest())


def summarize(df, group):
    if df.duplicated(["site", "day"]).any() or df.empty:
        raise ValueError("Bad external cohort")
    out = {}
    for variant in NAMES:
        scores = df.filter(regex="^" + variant + "_").copy()
        scores.columns = scores.columns.str.removeprefix(variant + "_")
        part = df[["site", "day", "actual", "good"]].join(scores)
        out[variant] = report(group + " " + variant, part)
    return out


def ranked(df):
    pairs = df.dropna(subset=["label"]).copy()
    if (pairs.groupby("site").label.nunique() < 5).any():
        raise ValueError("Too few unique outcomes")
    pairs["actual"] = realized(pairs, "site", "label")
    pairs["good"] = (pairs.actual >= 0.85).astype(int)
    return pairs


def observation(site, day):
    if site == "burnaby":
        return outcome(site, day)
    values = changes(site, day)
    return np.mean(values) if values else None


def evaluate(digest):
    saved = camera.verified(FROZEN, digest)
    read_mapping(saved["mapping"])
    ca = pd.DataFrame(saved["canada"])
    ca["label"] = [
        observation(r.site, date.fromisoformat(r.day)) for r in ca.itertuples()
    ]
    main = ranked(ca[ca.site != "burnaby"])
    separate = ranked(ca[ca.site == "burnaby"])
    images = pd.read_csv(DATA / "camera-study/pairs.csv")[
        ["site", "day", "median"]
    ].rename(columns={"median": "label"})
    parks = ranked(
        images.merge(
            pd.DataFrame(saved["parks"]), on=["site", "day"], validate="one_to_one"
        )
    )
    if len(parks) != 57:
        raise ValueError("Incomplete paired camera pilot")
    fresh = main[main.site.isin(EXTRA)]
    # Additional dates with no prior v0.7 forecast, including the four new locations.
    added = main[~main.day.isin(set(map(str, DAYS + WINTER)))]
    cohorts = {
        "season": main,
        "new_sites": fresh,
        "added_dates": added,
        "burnaby": separate,
        "parks": parks,
    }
    results = {name: summarize(df, name) for name, df in cohorts.items()}
    by_site = main.groupby("site").size().to_dict()
    print("Sites", by_site)
    save(
        CACHE / "external.json",
        {"forecast_digest": digest, "sites": by_site, "cohorts": results},
    )
    pd.concat([main, separate, parks], ignore_index=True).to_csv(
        CACHE / "external.csv", index=False
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-missing", action="store_true")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--freeze", metavar="MAPPING_SHA256")
    action.add_argument("--evaluate", metavar="FORECAST_SHA256")
    args = parser.parse_args()
    if args.freeze:
        freeze(args.freeze, args.allow_missing)
    else:
        evaluate(args.evaluate)
