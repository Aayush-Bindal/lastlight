"""Checks for site isolation, missing observations and selection ties."""

import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from . import east, transfer
from .fetch import CUTOFF, EAST, WEST, path
from .fields import hours_since_run
from .outcomes import TRAIN, VIEWS


class TransferTests(unittest.TestCase):
    def test_calendar_and_site_isolation(self):
        self.assertEqual(len(transfer.KEYS), 1407)
        self.assertFalse(set(transfer.SITES) & set(TRAIN))
        self.assertFalse(set(east.POINTS) & set(VIEWS))
        self.assertEqual(len(east.KEYS), 300)
        for site, day in east.KEYS:
            self.assertGreaterEqual(day, CUTOFF)
            self.assertGreaterEqual(hours_since_run(east.POINTS[site], day)[0], 8.75)
            self.assertNotEqual(path(day, 12, EAST), path(day, 12, WEST))
        self.assertEqual(len({day for _, day in east.KEYS}), 51)

    def test_forecast_ties_and_uninformative_sites(self):
        np.testing.assert_allclose(transfer.top([2, 3, 2, 0], 2), [0.5, 1, 0.5, 0])
        with self.assertRaises(ValueError):
            transfer.top([1, float("nan")], 1)
        g = pd.DataFrame(
            {"target": np.arange(20), **{k: np.ones(20) for k in transfer.METHODS}}
        )
        row = transfer.by_site(g, False)["metrics"]["change"]
        self.assertAlmostEqual(row["precision"], 0.15)
        self.assertAlmostEqual(row["agreement"], 0.5)
        empty = pd.DataFrame({"site": ["A"] * 30, "peak": np.zeros(30)})
        self.assertEqual(transfer.summarize(empty, "peak")["skipped"], {"A": 30})

    def test_no_view_substitution_or_label_before_forecast(self):
        with (
            patch.object(transfer, "series", return_value={}),
            patch.object(transfer, "shift", side_effect=[None, 1.0]),
            patch.object(transfer, "strength", side_effect=[0.2, 0.4]),
        ):
            change, peak = transfer.observed(["left", "right"], None)
            self.assertIsNone(change)
            self.assertAlmostEqual(peak, 0.3)
        with (
            patch.object(
                transfer.camera,
                "verified",
                return_value={
                    "models": transfer.MODEL_SHA,
                    "forecasts": [{"site": "A", "day": "wrong"}],
                },
            ),
            patch.object(transfer, "observed") as read,
        ):
            with self.assertRaises(ValueError):
                transfer.evaluate("digest", True)
            read.assert_not_called()
