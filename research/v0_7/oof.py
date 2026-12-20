"""Generate out-of-time calibration rows without the entire test city."""

import numpy as np
import pandas as pd

from . import calibrate as v6
from .fetch import OUT

CACHE = OUT / "adjusted"
KEY = ["city", "day"]


def inner(rows, matrix, omit):
    dates = sorted(rows.day.unique())
    if len(dates) != 180 or omit not in set(rows.city):
        raise ValueError("Expected a known city to withhold")
    frames = []
    pool = rows.city != omit
    for i in range(60, len(dates), 30):
        train = pool & (rows.day < dates[i])
        test = pool & rows.day.isin(dates[i : i + 30])
        trained = v6.fit(matrix[train], rows[train])
        frames.append(
            rows.loc[test, v6.TARGETS].join(v6.predict(trained, matrix[test]))
        )
    return pd.concat(frames)


def run():
    CACHE.mkdir(exist_ok=True, parents=True)
    rows, cubes = v6.load()
    if len(rows) != 1791 or rows.city.nunique() != 10 or rows.day.max() != "2016-05-31":
        raise ValueError("Unexpected study")
    for name, matrix in zip(
        v6.VARIANTS, (v6.features(cubes), v6.temporal.windows(rows, cubes)), strict=True
    ):
        reference = pd.read_csv(OUT / f"{name}-regional.csv")
        cutoff = reference.day.min()
        for city in sorted(rows.city.unique()):
            path = CACHE / f"{name}-{city}.csv"
            if path.exists():
                df = pd.read_csv(path)
            else:
                df = inner(rows, matrix, city)
            train = df[df.day < cutoff]
            test = reference[reference.city == city]
            if city in set(df.city) or df.duplicated(KEY).any() or len(train) != 540:
                raise ValueError("Invalid inner predictions")
            rebuilt = v6.apply(v6.calibrator(train), test)
            np.testing.assert_allclose(rebuilt.percentile, test.percentile, atol=1e-9)
            if not path.exists():
                tmp = path.with_suffix(".tmp")
                df.to_csv(tmp, index=False)
                tmp.replace(path)
            print(name, city, len(df), flush=True)


if __name__ == "__main__":
    run()
