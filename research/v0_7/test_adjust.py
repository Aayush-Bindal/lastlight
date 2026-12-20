"""Synthetic tests for the v0.6 score adjustment."""

import unittest

import numpy as np
import pandas as pd

from .adjust import HIGH, RETAIN, heldout, learn, transform
from .diagnose import adjusted
from .high_scores import performance


def sample():
    raw = np.linspace(0.1, 0.72, 100)
    rows = pd.DataFrame(
        {
            "city": "X",
            "day": range(len(raw)),
            "saanjh": raw,
            "event": raw,
            "order": raw,
            "good": (raw > 0.61).astype(float),
            "residual": np.cos(50 * raw),
        }
    )
    return rows


class AdjustmentChecks(unittest.TestCase):
    def test_score_is_monotone_bounded_and_frozen(self):
        rows = sample()
        fit = learn(rows)
        grid = np.linspace(0, 1, 1001)
        pred = transform(fit, grid)
        self.assertTrue(pred.adjusted.is_monotonic_increasing)
        self.assertTrue(
            np.all((pred.adjusted >= 0) & (pred.adjusted <= pred.percentile))
        )
        self.assertGreater(np.ptp(pred.percentile - pred.adjusted), 0.01)
        self.assertAlmostEqual(
            pred.adjusted.iloc[650], transform(fit, [0.65]).adjusted.iat[0]
        )
        self.assertAlmostEqual(pred.adjusted.iat[50], pred.percentile.iat[50])
        self.assertGreater(pred.adjusted.iat[-1], 0.90)
        self.assertLess(fit["weight"], fit["unconstrained"])
        training = transform(fit, rows.saanjh)
        self.assertGreaterEqual(
            ((training.adjusted >= HIGH) & (rows.good == 1)).sum(), RETAIN * fit["hits"]
        )

    def test_exclusions_and_bad_inputs(self):
        a = sample()
        with self.assertRaises(ValueError):
            heldout(a, a, location=True)
        with self.assertRaises(ValueError):
            heldout(a, a.assign(city="other"), forward=True)
        with self.assertRaises(ValueError):
            learn(pd.concat([a, a]))
        with self.assertRaises(ValueError):
            learn(a.assign(saanjh=1.1))
        with self.assertRaises(ValueError):
            transform(learn(a), [np.nan])
        with self.assertRaises(ValueError):
            learn(a.assign(good=(a.day < 30).astype(float)))

    def test_accuracy_counts_and_target_independence(self):
        a = sample()
        b = a.assign(city="test", day=a.day + 100)
        c = heldout(a, b, location=True, forward=True)
        d = heldout(
            a,
            b.assign(residual=-b.residual, good=1 - b.good),
            location=True,
            forward=True,
        )
        np.testing.assert_allclose(c.adjusted, d.adjusted)
        stats = performance(c.assign(actual=0.5))
        for result in stats["methods"].values():
            t = result["thresholds"]["80"]
            self.assertEqual(t["hits"] + t["missed"], stats["events"])
            self.assertEqual(t["hits"] + t["false"], t["called"])

    def test_replay_keeps_old_scores(self):
        data = sample()
        mapping = learn(data)
        rank = transform(mapping, data.saanjh)
        cases = pd.DataFrame(
            {"single_saanjh": data.saanjh, "single_percentile": rank.percentile}
        )
        out = adjusted(cases, {"single": mapping})
        np.testing.assert_allclose(out.single_adjusted, rank.adjusted)
        pd.testing.assert_frame_equal(out[cases.columns], cases)
        with self.assertRaises(AssertionError):
            adjusted(cases.assign(single_percentile=1.0), {"single": mapping})
