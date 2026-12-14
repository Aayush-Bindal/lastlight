"""Offline integration checks. Only load joblib files you trained locally."""

import json

import joblib
import numpy as np
import pandas as pd
from features import OUT, dataset, labels, read_run
from train import METHODS, PROBS, evaluate, inputs, read_predictions, select, splits


def verify():
    days = {d for _, d in labels()}
    assert len(days) == 180
    for day in sorted(days):
        for lead in (12, 18):
            read_run(day, lead)

    reference = None
    for source in ("gfs", "era"):
        path = OUT / source
        df = dataset(source)
        assert len(df) == 1791 and df.good.sum() == 270
        if reference is not None:
            pd.testing.assert_frame_equal(
                reference, df[["city", "day", "good", "residual"]]
            )
        reference = df[["city", "day", "good", "residual"]]
        x = inputs(df)
        bundle = joblib.load(path / "models.joblib")
        assert bundle["source"] == source and bundle["features"] == list(x)
        for name in METHODS[1:]:
            model = bundle["models"][name]
            sample = select(x.head(10), name)
            output = (
                model.predict_proba(sample)[:, 1]
                if name in PROBS
                else model.predict(sample)
            )
            assert len(output) == 10 and np.isfinite(output).all()

        report = json.loads((path / "metrics.json").read_text())
        for protocol in ("future", "cities"):
            pred = read_predictions(path / f"{protocol}.csv")
            expected = pd.concat(
                [
                    test.assign(fold=i)
                    for i, (_, test) in enumerate(splits(df, protocol))
                ]
            )
            cols = ["city", "day", "good", "residual", "fold"]
            pd.testing.assert_frame_equal(
                pred[cols], expected[cols].reset_index(drop=True)
            )
            np.testing.assert_allclose(pred.cloud, 1 - expected.total / 100, atol=1e-12)
            assert np.isfinite(pred[METHODS]).all().all()
            assert ((pred[PROBS] >= 0) & (pred[PROBS] <= 1)).all().all()
            assert [r["model"] for r in report[protocol]] == METHODS
            assert len(report["groups"][protocol]) == (
                40 if protocol == "future" else 10
            )
            for row, recalculated in zip(report[protocol], evaluate(pred)):
                for key, value in recalculated.items():
                    if key not in ("model", "calibration"):
                        if row[key] is None:
                            assert np.isnan(value)
                        else:
                            np.testing.assert_allclose(row[key], value, atol=1e-10)
                if row["model"] in PROBS:
                    assert sum(n for n, _, _ in row["calibration"]) == len(pred)
                    np.testing.assert_allclose(
                        row["calibration"], recalculated["calibration"]
                    )
        print(source, "verified", flush=True)
    (OUT / "status.txt").write_text(
        "360/360 GFS grids validated. Both sources, fitted models and prediction files checked."
    )


if __name__ == "__main__":
    verify()
