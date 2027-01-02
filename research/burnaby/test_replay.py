"""Offline invariants using synthetic inputs, with no archived data required."""

import json
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from . import DAYS, report, runs


class ReplayTest(unittest.TestCase):
    def test_calendar_and_grid(self):
        for day in DAYS:
            target, points, params = runs.query(day, "gfs_global")
            self.assertEqual(len(points), 16)
            self.assertEqual(params["run"], f"{day}T12:00")
            self.assertEqual(target.date(), day + timedelta(days=1))

    def test_reject_mismatched_or_late_cycles(self):
        d = DAYS[0]
        with TemporaryDirectory() as root, patch.object(runs, "OUT", Path(root)):
            path = Path(root) / "weather" / f"{d}-gfs_global.json"
            path.parent.mkdir()
            for day, hour in [(d, 18), (DAYS[1], 12), (d, 6)]:
                query = runs.query(day, "gfs_global", hour)[2]
                path.write_text(json.dumps({"query": query, "data": []}))
                if hour == 6:
                    self.assertEqual(runs.get(d, "gfs_global")[1], f"{d}T06:00")
                else:
                    with self.assertRaises(ValueError):
                        runs.get(d, "gfs_global")

    def test_calendar_must_match(self):
        rows = pd.DataFrame({"day": list(map(str, DAYS))})
        report.validate(rows)
        for bad in [rows.iloc[:-1], rows.iloc[::-1], pd.concat([rows, rows.iloc[:1]])]:
            with self.assertRaises(ValueError):
                report.validate(bad)

    def test_missing_is_not_zero_and_ties_get_half_credit(self):
        rows = pd.DataFrame(
            {
                "reference": [1, 1, 51, 85, 0],
                "warm_percent": [1, 1, 2, 3, 0],
                "colour": ["grey", "grey", "some colour", "colourful", "grey"],
                "setup": "cm4-window-4",
                "test": [0, 0, 1, 1, None],
            }
        )
        with patch.object(report, "KEYS", ["test"]):
            stats = report.metrics(rows).iloc[0]
        self.assertEqual(stats.days, 4)
        self.assertEqual(stats.pairs, 5)
        self.assertAlmostEqual(stats.agreement, 0.9)
        self.assertEqual(stats.colour_vs_grey, 1)
