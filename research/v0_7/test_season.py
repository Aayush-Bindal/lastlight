"""Synthetic checks for the independent forecast and label stages."""

from unittest import TestCase

import numpy as np
import pandas as pd

from .season import forecast_frame, ranked
from .support import supported


class SeasonChecks(TestCase):
    def test_mapping_cannot_see_outcomes_or_overlapping_dates(self):
        forecast = pd.DataFrame(
            {"day": ["2016-02-01"], "site": ["A"], "single": [0.3], "temporal": [0.5]}
        )
        item = {
            "through": "2016-01-31",
            "levels": [0, 1],
            "percentile": [0, 1],
            "weight": 0.2,
            "unconstrained": 0.4,
        }
        mapping = {k: item for k in ["single", "temporal"]}
        scores = forecast_frame(forecast, mapping)
        self.assertEqual(scores.single_adjusted.iat[0], 0.3)
        self.assertEqual(scores.temporal_adjusted.iat[0], 0.5)
        with self.assertRaises(ValueError):
            forecast_frame(forecast.assign(day="2016-01-31"), mapping)

    def test_outcome_ranks_are_per_site(self):
        observed = pd.DataFrame(
            {
                "site": ["A"] * 6 + ["B"] * 5,
                "label": [0, 1, 2, 3, 4, None, 100, 101, 102, 103, 104],
            }
        )
        valid = ranked(observed)
        self.assertEqual(len(valid), 10)
        self.assertEqual(valid.good.sum(), 2)
        np.testing.assert_allclose(valid.actual.iloc[:5], valid.actual.iloc[5:])

    def test_support_only_reduces_the_discount(self):
        p = [0.92] * 3
        a = [0.84] * 3
        np.testing.assert_allclose(supported(p, a, [0.8, 0.9, 1]), [0.84, 0.88, 0.92])
        with self.assertRaises(ValueError):
            supported(p, a, [1])
        with self.assertRaises(ValueError):
            supported(a, p, p)
