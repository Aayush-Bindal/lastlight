"""Synthetic invariants. No private data or server access."""

import unittest

import numpy as np
import pandas as pd

from research.v0_7.test_visitors import scorer, submission
from research.v0_7.visitors import evaluate

from .model import features, fit, intersection, predict
from .visitors import paired


class ModelTest(unittest.TestCase):
    def test_geometry(self):
        self.assertTrue(np.allclose(intersection(4), [21, 66.5, 125.3], atol=1))
        x = np.zeros((1, 16, 3))
        self.assertEqual(features(x).direct.item(), 1.0)
        x[0, [1, 6, 11], 0] = 1
        self.assertLess(features(x).direct.item(), 0.25)
        self.assertTrue(features(x, local=True).equals(features(x * 0, local=True)))

    def test_reject_partial_or_corrupt_inputs(self):
        for x in [
            np.zeros((1, 15, 3)),
            np.full((1, 16, 3), np.nan),
            np.full((1, 16, 3), 1.01),
        ]:
            with self.assertRaises(ValueError):
                features(x)

    def test_reflection_and_no_batch_scaling(self):
        rng = np.random.default_rng(13)
        x = rng.random((50, 16, 3))
        labels = pd.DataFrame(
            {
                "site": ["a", "b"] * 25,
                "day": range(50),
                "shift": rng.normal(size=50),
                "peak": rng.random(50),
            }
        )
        model = fit(features(x), labels)
        reverse = np.concatenate([x[:, :6], x[:, 11:], x[:, 6:11]], axis=1)
        scores = predict(model, x)
        np.testing.assert_allclose(scores, predict(model, reverse))
        self.assertAlmostEqual(scores[0], predict(model, x[:1])[0])
        self.assertTrue(((scores >= 0) & (scores <= 1)).all())

    def test_rating_comparison_is_paired(self):
        record = submission(3)
        result = evaluate(
            [
                ("a", record),
                ("b", submission(4, paired=False)),
                ("c", dict(record, consent=False)),
            ],
            {},
            score=scorer,
            summarize_pairs=paired,
        )
        self.assertEqual(result["paired_evenings"], 1)
        self.assertEqual(
            result["paired_summary"]["adjusted_score"]["mean_absolute_gap"],
            abs(80 - 25 * (record["stars"] - 1)),
        )
        self.assertIsNone(result["paired_summary"]["adjusted_score"]["ranking_auc"])
