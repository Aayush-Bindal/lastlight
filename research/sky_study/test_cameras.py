import unittest
from datetime import datetime, timedelta

from .cameras import observations, window
from .common import SITES, START, decision, event


class CameraTests(unittest.TestCase):
    def test_strict_source(self):
        r = dict(file="sky_20250505_2100.png", average=dict(r=5, g=4, b=9))
        for rows in [
            [r, r],
            [dict(r, source="weather-backfill")],
            [dict(r, average=dict(r=-1, g=0, b=1))],
        ]:
            with self.assertRaises(ValueError):
                observations(rows)

    def test_coverage(self):
        center = datetime(2025, 5, 1, 20)
        points = {
            center + timedelta(minutes=i * 5 + 2): (80 + i, 90, 80)
            for i in range(-5, 6)
        }
        self.assertEqual(window(points, center)["peak_min"], 25)
        self.assertIsNone(window(dict.fromkeys(points, (1, 1, 1)), center))
        points[center + timedelta(minutes=-30)] = (1, 1, 1)
        del points[center + timedelta(minutes=2)]
        self.assertIsNone(window(points, center))

    def test_both_cutoffs(self):
        for site in SITES:
            t, _ = event(site, START)
            self.assertGreaterEqual(t - decision(START), timedelta(minutes=45))
