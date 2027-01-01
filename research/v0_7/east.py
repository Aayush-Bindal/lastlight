"""Independent camera holdout, sampled by calendar and forecast availability only."""

from time import monotonic, sleep

from .fetch import CUTOFF, EAST, SEASON, path, subset
from .fields import grid, hours_since_run

# From SkyPixel settings titles. CYQW and CYPD longitudes are minute precision.
AIRFIELDS = {
    "cydn": ("manitoba-dauphin-cydn", (51, 6, 3), (100, 3, 9)),
    "cyqw": ("saskatchewan-north-battleford-cyqw", (52, 46, 9), (108, 14, 0)),
    "cyyw": ("ontario-armstrong-airport-cyyw", (50, 17, 25), (88, 54, 35)),
    "cyhu": ("quebec-st-hubert-airport-cyhu", (45, 31, 3), (73, 25, 1)),
    "czbf": ("new-brunswick-bathurst-airport-czbf", (47, 37, 46), (65, 44, 25)),
    "cyca": ("newfoundland-cartwright-airport-cyca", (53, 40, 57), (57, 2, 31)),
    "cypd": ("nova-scotia-port-hawkesbury-cypd", (45, 39, 24), (61, 22, 0)),
}


def degrees(d, m, s):
    return d + m / 60 + s / 3600


POINTS = {
    key: (degrees(*lat), -degrees(*lon)) for key, (_, lat, lon) in AIRFIELDS.items()
}
DATES = [d for d in SEASON if d >= CUTOFF][::4]
KEYS = [
    (s, d)
    for d in DATES
    for s, p in POINTS.items()
    if 8.75 <= hours_since_run(p, d)[0] < 18
]


def fetch(deadline=None):
    path(DATES[0], 12, EAST).parent.mkdir(parents=True, exist_ok=True)
    # Spread early downloads over the entire calendar without seeing labels.
    for i, d in enumerate(d for offset in range(5) for d in DATES[offset::5]):
        for lead in (12, 18):
            while True:
                if deadline is not None and monotonic() >= deadline:
                    raise SystemExit("Time budget reached. Rerun to resume.")
                if subset((d, lead), EAST):
                    break
                if deadline is None:
                    raise SystemExit("Grid unavailable. Resume later.")
                print("Archive unavailable. Pausing for five minutes.", flush=True)
                sleep(min(300, max(0, deadline - monotonic())))
            grid(d, lead, EAST)
        print(i + 1, "of", len(DATES), "complete", flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true", required=True)
    parser.parse_args()
    fetch()
