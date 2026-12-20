"""Private colour observations for the 0.7 experiment. No forecast features here."""

import json
from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from statistics import mean

from research.sky_study.cameras import CAMS, PACIFIC, RAW, observations
from research.sky_study.common import SITES
from sunset_model.sky import sunset

from .fetch import CUTOFF, DATA, DAYS, EXTERNAL

LOCATIONS = {
    **SITES,
    "calgary": (51.05, -114.07),
    "tofino": (49.12, -125.89),
    "burnaby": (49.25, -122.97),
}
CAMERAS = {
    **CAMS,
    "calgary": ("MwcqP3ta6RI",),
    "tofino": ("AovvFApVnKc", "g2HGBY2v-wo"),
}
TRAIN = ("white_rock", "whistler", "calgary")


def schedule(training):
    for d in DAYS:
        if training == (d < CUTOFF):
            for site in TRAIN if training else CAMERAS:
                yield site, d
    if not training:
        for d in EXTERNAL:
            yield "burnaby", d


def heat(rgb):
    r, g, b = rgb
    # Pink may have strong blue, but must still have red in excess of green.
    red = max(0, r - (g + b) / 2)
    return red / (40 + max(rgb)) * min(1, max(rgb) / 100)


def strength(points, t):
    values = []
    for minute in range(-30, 31, 5):
        for offset in (0, 1, -1, 2, -2):
            at = t + timedelta(minutes=minute + offset)
            if at in points:
                values.append(points[at])
                break
        else:
            if minute == 0:
                return None
    if len(values) < 11 or len(set(values)) < 5:
        return None
    return mean(sorted(map(heat, values))[-3:])


@lru_cache
def series(camera):
    return observations(json.loads((RAW / camera / "output.json").read_bytes()))


@lru_cache
def burnaby():
    raw = (DATA / "skypixel-audit/days.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "f58f2f3538e8e17db4d4b220be0e81be44fb20dd7eff5b9bd000c60e686460d4"
    ):
        raise ValueError("Unexpected report revision")
    return {r["date"]: r for r in json.loads(raw)["days"]}


def outcome(site, day):
    t = (
        sunset(day, *LOCATIONS[site])[0]
        .astimezone(PACIFIC)
        .replace(tzinfo=None, second=0)
    )
    if site == "burnaby":
        row = burnaby()[day.isoformat()]
        when = datetime.fromisoformat(str(day) + "T" + row["sunset_local"])
        if (
            row["setup_ids"] != ["cm4-window-4"]
            or abs((when - t).total_seconds()) > 300
        ):
            raise ValueError("Camera setup or sunset mismatch")
        return row["sky"]["warm_sky_percent"]
    vals = []
    for cam in CAMERAS[site]:
        points = series(cam)
        peak = strength(points, t)
        base = strength(points, t - timedelta(minutes=90))
        if peak is None or base is None:
            return None
        vals.append(0.5 * peak + 0.5 * max(0, peak - base))
    return mean(vals)
