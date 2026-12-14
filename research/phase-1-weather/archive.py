"""Download only two cloud subsets per study date. Re-run to resume."""

import csv
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2] / "local-data"
OUT = ROOT / "weather-study"
FIELDS = [
    f"Total_cloud_cover_{level}_cloud_6_Hour_Average"
    for level in ("entire_atmosphere", "low", "middle", "high")
]
FIELDS[0] = FIELDS[0].replace("atmosphere_cloud", "atmosphere")
BASE = "https://tds.gdex.ucar.edu/thredds/ncss/grid/files/d084001/"


def fetch(key):
    day, lead = key
    path = OUT / f"{day}-{lead}.nc"
    if path.exists() and 440000 <= path.stat().st_size < 500000:
        return
    d = day.replace("-", "")
    url = BASE + f"{d[:4]}/{d}/gfs.0p25.{d}12.f{lead:03}.grib2?"
    url += urlencode(
        {
            "var": ",".join(FIELDS),
            "north": 50,
            "south": 22,
            "west": -129,
            "east": -69,
            "accept": "netcdf",
        }
    )
    time.sleep(1)
    for i in range(4):
        try:
            with urlopen(url, timeout=45) as f:
                raw = f.read(4_000_000)
            # 4 float grids of 113 x 241 cells plus the NCSS header.
            if not raw.startswith(b"CDF") or not 440000 <= len(raw) < 500000:
                raise OSError("Incomplete or unexpected grid")
            temp = path.with_suffix(".tmp")
            temp.write_bytes(raw)
            temp.replace(path)
            return
        except OSError as exc:
            if getattr(exc, "code", None) == 429:
                if i == 3:
                    raise
                time.sleep(max(60, int(exc.headers.get("Retry-After", "60"))))
                continue
            if getattr(exc, "code", None) in (400, 403):
                raise
            if i == 3:
                raise OSError(f"Unable to download {key}. Re-run to resume.") from exc
            else:
                time.sleep(2**i)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with (ROOT / "stanford/sunset_quality_scores.csv").open() as stream:
        dates = sorted({r["Date"] for r in csv.DictReader(stream)})
    # Spread partial runs across seasons without consulting the outcomes.
    keys = [(d, h) for offset in range(5) for d in dates[offset::5] for h in (12, 18)]
    for i, key in enumerate(keys, 1):
        (OUT / "status.txt").write_text(
            f"{i - 1}/{len(keys)} complete. Checking {key}."
        )
        fetch(key)
        if i % 20 == 0:
            print(i, "of", len(keys), flush=True)
    (OUT / "status.txt").write_text(
        f"{len(keys)}/{len(keys)} downloaded. Run verify.py after training."
    )
