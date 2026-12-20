"""Run from the project root with unittest discovery."""

import unittest

import numpy as np
import pandas as pd

from .calibrate import BASE_RATE, apply, calibrator, earlier_folds, metrics


class CalibrationChecks(unittest.TestCase):
    def test_reference_is_frozen_and_ties_share_midrank(self):
        frame = pd.DataFrame(
            {
                "city": ["A"] * 4,
                "day": range(4),
                "event": [0.05, 0.15, 0.15, 0.6],
                "order": [0.2, 0.4, 0.4, 0.8],
                "good": [0, 0, 1, 1],
            }
        )
        frame["saanjh"] = (frame.event + frame.order) / 2
        mapping = calibrator(frame)
        scores = apply(mapping, frame)
        np.testing.assert_allclose(scores.percentile, [0.125, 0.5, 0.5, 0.875])
        for key in ("anchored", "probability", "percentile"):
            self.assertTrue(scores[key].is_monotonic_increasing)
            self.assertAlmostEqual(
                scores[key][1], apply(mapping, frame.iloc[[1]])[key].iat[0]
            )
        self.assertAlmostEqual(scores.anchored[1], BASE_RATE)
        self.assertAlmostEqual(
            metrics(scores)["saanjh"]["auc"], metrics(scores)["percentile"]["auc"]
        )
        with self.assertRaises(ValueError):
            calibrator(pd.concat([frame, frame]))
        with self.assertRaises(ValueError):
            apply(mapping, frame.assign(order=np.nan))

    def test_expanding_folds(self):
        frame = pd.DataFrame(
            {"city": ["A"] * 180 + ["B"] * 180, "day": list(range(180)) * 2}
        )
        for omit in ("B", None):
            folds = list(earlier_folds(frame, omit))
            self.assertEqual(len(folds), 3)
            for train, test in folds:
                self.assertLess(frame[train].day.max(), frame[test].day.min())
                self.assertNotIn(omit, frame[train].city.values)
            inner = folds[0][1] | folds[1][1]
            outer = folds[2][1]
            self.assertFalse((inner & outer).any())
            self.assertNotIn(omit, frame[inner].city.values)
            self.assertEqual(set(frame[outer].city), {"B"} if omit else {"A", "B"})
            self.assertEqual(frame[outer].day.min(), 120)


if __name__ == "__main__":
    unittest.main()
