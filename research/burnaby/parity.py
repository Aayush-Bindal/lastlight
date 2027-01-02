"""Run the website functions on the exact archived weather for each evening."""

import json
import subprocess
from pathlib import Path

import pandas as pd

from . import DAYS, OUT, ROOT
from .weather_scores import replay


def check(days, df):
    cases = []
    for day in days:
        _, _, bearing, _, _, _, weather = replay(day)
        row = df.loc[df.day == str(day)]
        cases.append(
            {
                "day": str(day),
                "bearing": bearing,
                "weather": weather,
                "standard": row.v05.item(),
                "experimental": row.snapshot_adjusted.item(),
            }
        )
    subprocess.run(
        ["node", str(Path(__file__).with_name("parity.mjs"))],
        cwd=ROOT,
        input=json.dumps(cases, allow_nan=False),
        text=True,
        check=True,
    )


if __name__ == "__main__":
    check(DAYS, pd.read_csv(OUT / "forecasts.csv"))
