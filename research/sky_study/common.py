"""Shared constants for the private camera and satellite study."""

import json
from datetime import date, timedelta, timezone
from pathlib import Path

from sunset_model.sky import sunset

DATA = Path(__file__).resolve().parents[2] / "local-data"
OUT = DATA / "sky-study"
START = date(2025, 10, 1)
END = date(2025, 11, 30)
SITES = {
    "white_rock": (49.0235357, -122.797924),
    "whistler": (50.1187095, -122.9545036),
}
LEAD = timedelta(minutes=45)


def days():
    for i in range((END - START).days + 1):
        yield START + timedelta(days=i)


def event(site, day):
    time, az = sunset(day, *SITES[site])
    return time.astimezone(timezone.utc), az


def decision(day):
    return min(event(s, day)[0] for s in SITES) - LEAD


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8")
    tmp.replace(path)
