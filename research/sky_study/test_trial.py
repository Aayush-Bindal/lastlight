import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from .trial import (
    LEAD,
    MODELS,
    assess,
    predictions,
    ratings,
    schedule,
    seals,
    station_errors,
)


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.events = schedule(date(2025, 1, 1), 90)
        self.k = next(iter(self.events))
        self.ss = self.events[self.k]
        self.cut = self.ss - LEAD
        self.base = dict(site=self.k[0], day=str(self.k[1]))
        self.rows = [
            dict(
                self.base,
                model=m,
                available_utc=(self.cut - timedelta(minutes=5)).isoformat(),
                issued_utc=self.cut.isoformat(),
                version="frozen",
                recommend="no",
                probability="",
            )
            for m in MODELS
        ]

    def test_receipts(self):
        self.assertEqual(len(predictions(self.rows, self.events)), 1)
        with TemporaryDirectory() as d:

            def call(t):
                return seals(Path(d), self.events, self.rows, t, True)

            self.assertEqual(call(self.ss), set())
            self.assertEqual(call(self.cut), {self.k})
            self.assertEqual(call(self.ss), {self.k})
            self.rows[0]["recommend"] = "yes"
            with self.assertRaises(ValueError):
                call(self.ss)
        self.rows[0]["issued_utc"] = self.ss.isoformat()
        with self.assertRaises(ValueError):
            predictions(self.rows, self.events)

    def test_votes(self):
        rows = [
            dict(
                self.base,
                consent="yes",
                observer=str(i),
                verdict=v,
                observed_utc=self.ss.isoformat(),
            )
            for i, v in enumerate(("worth", "ordinary", "blocked", "worth", "ordinary"))
        ]
        self.assertEqual(ratings(rows[:3], self.events), ({}, 1))
        self.assertEqual(ratings(rows[:4], self.events), ({self.k: True}, 1))
        self.assertEqual(ratings(rows, self.events), ({}, 1))
        with self.assertRaises(ValueError):
            ratings(rows + rows, self.events)
        rows[0]["consent"] = "no"
        with self.assertRaises(ValueError):
            ratings(rows, self.events)

    def test_station(self):
        r = dict(
            self.base,
            station="abc",
            distance_km=10,
            observed_utc=self.ss.isoformat(),
            visibility_km=5,
            predicted_visibility_km=8,
            cloud_pct=90,
            predicted_cloud_pct=70,
            forecast_issued_utc=self.cut.isoformat(),
        )
        out = station_errors(
            [
                dict(r, distance_km=80),
                dict(r, forecast_issued_utc=self.ss.isoformat()),
                r,
            ],
            self.events,
        )
        self.assertEqual(out["out_of_scope"], 2)
        self.assertEqual(out["cloud_pct"]["mean_absolute_error"], 20)
        self.assertEqual(out["visibility_km"]["mean_absolute_error"], 3)

    def test_release_is_never_automatic(self):
        self.assertEqual(assess(self.events, {}, {}, 0)["decision"], "hold")
        labels = {k: k[1].toordinal() % 2 == 0 for k in self.events}
        pred = {
            k: {"live": (not y, None), "candidate": (y, None)}
            for k, y in labels.items()
        }
        out = assess(self.events, pred, labels, 0)
        self.assertEqual(out["decision"], "manual review only")
        self.assertEqual(out["interval95"], [1, 1])
        self.assertIsNone(out["cities"]["all"]["live"]["brier"])
        self.assertEqual(
            assess(self.events, pred, {k: not y for k, y in labels.items()}, 0)[
                "decision"
            ],
            "hold",
        )
