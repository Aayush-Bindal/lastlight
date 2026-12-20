"""Checks use invented readings and cloud fractions only."""

import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

from . import camera_model as model
from .fetch import WINTER
from .fields import nearest
from .outcomes import heat, schedule, shift, strength
from .winter import AIRPORT_KEYS, KEYS, intervals


class CameraChecks(unittest.TestCase):
    def test_change_can_distinguish_two_blue_skies(self):
        t = datetime(2025, 5, 2, 19)
        readings = {
            t + timedelta(minutes=i * 5): (50 + i, 110, 140) for i in range(-14, 15)
        }
        self.assertAlmostEqual(shift(readings, t), 0)
        for i in range(-2, 3):
            readings[t + timedelta(minutes=i * 5)] = (80 + i, 110, 140)
        self.assertGreater(shift(readings, t), 0)
        self.assertEqual(strength(readings, t), 0)
        readings.pop(t + timedelta(hours=1))
        self.assertIsNone(shift(readings, t))

    def test_airports_are_independent_and_resampling_is_paired(self):
        self.assertFalse(
            set(AIRPORT_KEYS) & set(KEYS + list(schedule(True)) + list(schedule(False)))
        )
        self.assertEqual(len(AIRPORT_KEYS), 156)
        f = pd.DataFrame(
            [
                {
                    "site": s,
                    "day": str(d),
                    "target": i,
                    "change": i,
                    "temporal": i,
                    "v07": i,
                    "open": i,
                }
                for i, (s, d) in enumerate(KEYS)
            ]
        )
        self.assertEqual(intervals(f)["temporal"], [0.0, 0.0])

    def test_incomplete_and_stalled_windows(self):
        center = datetime(2025, 5, 2, 19)
        points = {
            center + timedelta(minutes=i * 5): (150 + i, 90, 75) for i in range(-6, 7)
        }
        self.assertGreater(strength(points, center), 0)
        self.assertIsNone(strength(dict.fromkeys(points, (240, 80, 60)), center))
        points.pop(center)
        self.assertIsNone(strength(points, center))
        self.assertEqual(heat((10, 20, 30)), 0)
        self.assertGreater(heat((230, 100, 180)), heat((30, 5, 15)))

    def test_holdout_and_ranking(self):
        learn = list(schedule(True))
        test = list(schedule(False))
        self.assertTrue(set(learn).isdisjoint(test))
        self.assertLess(max(d for _, d in learn), min(d for _, d in test))
        self.assertFalse(
            any(d in WINTER or s in ("tofino", "burnaby") for s, d in learn)
        )
        frame = pd.DataFrame(
            [
                {"site": s, "day": str(d), "target": i, "x": i}
                for i, (s, d) in enumerate(learn[:12])
            ]
        )
        a = model.fit(frame, ["x"])
        b = model.fit(
            frame.assign(target=frame.target + 100 * (frame.site == "whistler")), ["x"]
        )
        self.assertEqual(a, b)
        for key, value in [("day", str(test[0][1])), ("site", "tofino")]:
            with self.assertRaises(ValueError):
                model.fit(frame.assign(**{key: value}), ["x"])
        with self.assertRaises(ValueError):
            model.fit(pd.concat([frame, frame]), ["x"])

    def test_control_and_ties(self):
        scores = model.compare([0, 0, 1], [0, 0, 0])
        self.assertEqual(scores, {"pairs": 2, "agreement": 0.5, "rho": None})
        self.assertEqual(model.compare([0, 1, 2], [2, 1, 0])["agreement"], 0)
        with self.assertRaises(ValueError):
            nearest(np.array([0.25, 0.5]), np.array([1.0]))
        with (
            TemporaryDirectory() as tmp,
            patch.object(model, "FREEZE", Path(tmp) / "predictions.json"),
        ):
            model.FREEZE.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Predictions changed"):
                model.evaluate("wrong digest")
