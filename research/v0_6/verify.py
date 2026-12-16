"""Recheck held-out coverage, output ranges and both locally fitted bundles."""

import json

import joblib
import numpy as np
import pandas as pd
from archive_rows import OUT, load
from model import features, predict
from temporal import windows
from train import splits
from transfer import blocked


def verify():
    rows, cubes = load()
    assert len(rows) == 1791 and rows.good.sum() == 270
    for name, x in [("weather", features(cubes)), ("temporal", windows(rows, cubes))]:
        bundle = joblib.load(OUT / f"{name}.joblib")
        assert bundle["rows"] == len(rows) and bundle["through"] == rows.day.max()
        s = predict(bundle, x)
        assert ((s >= 0) & (s <= 1)).all().all()
        np.testing.assert_allclose(s.iloc[:1], predict(bundle, x.iloc[:1]))
    for protocol in ("future", "cities", "transfer"):
        tests = (
            [rows[b] for _, b in blocked(rows)]
            if protocol == "transfer"
            else [test for _, test in splits(rows, protocol)]
        )
        expected = pd.concat(
            [test.assign(fold=i) for i, test in enumerate(tests)], ignore_index=True
        )
        previous = None
        for prefix in ("", "temporal-"):
            data = pd.read_csv(OUT / f"{prefix}{protocol}.csv")
            pd.testing.assert_frame_equal(
                data[list(expected)], expected, check_dtype=False
            )
            assert not data.duplicated(["city", "day"]).any()
            assert np.isfinite(data[["event", "order", "saanjh"]]).all().all()
            np.testing.assert_allclose(data.saanjh, (data.event + data.order) / 2)
            if previous is not None:
                np.testing.assert_allclose(previous, data.single)
            previous = data.saanjh
            ref = json.loads(
                (OUT / ("temporal.json" if prefix else "metrics.json")).read_text()
            )
            report = (
                json.loads((OUT / "transfer.json").read_text())
                if not prefix and protocol == "transfer"
                else ref[protocol]
            )
            assert report["rows"] == len(data)
            # Independent Mann-Whitney calculation, half credit on tied predictions.
            auc = []
            for (city, _), part in data.groupby(["city", "fold"]):
                n = part.good.sum()
                if 0 < n < len(part):
                    wins = part.saanjh.rank()[part.good == 1].sum() - n * (n + 1) / 2
                    auc.append((city, wins / (n * (len(part) - n))))
            mean = pd.DataFrame(auc).groupby(0)[1].mean().mean()
            np.testing.assert_allclose(mean, report["methods"]["saanjh"]["auc"])
        print(protocol, len(expected), "verified", flush=True)


if __name__ == "__main__":
    verify()
