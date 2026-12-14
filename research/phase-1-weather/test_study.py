import io
import json
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import numpy as np
import pandas as pd
from features import era, features, gfs
from train import INPUTS, TARGETS, inputs, metrics, splits


class StudyTests(unittest.TestCase):
    def test_weighted_auc(self):
        from train import weighted_auc

        # One positive ties the top negative, the other loses both pairs.
        s = np.array([2, 0, 2, 1])
        pos = np.array([True, True, False, False])
        w = np.array([[1, 1, 1, 1], [2, 0, 1, 0], [0, 0, 1, 1]])
        np.testing.assert_allclose(
            weighted_auc(s, pos, w, np.array([4, 2, 0])), [0.375, 0.5, np.nan]
        )

    def test_multiday_utc(self):
        # Same hour on different days must use different cells. The last
        # half hour of day one also needs the first reading of day two.
        start = datetime(2016, 1, 1, tzinfo=UTC)
        point = (40, -75)
        batch = ("A", start.date(), start.date() + timedelta(days=1), [point])
        fields = [
            "cloud_cover",
            "cloud_cover_low",
            "cloud_cover_mid",
            "cloud_cover_high",
            "relative_humidity_2m",
            "precipitation",
        ]
        hourly = {key: list(range(48)) for key in fields}
        hourly["time"] = [int(start.timestamp()) + h * 3600 for h in range(48)]
        payload = [
            {
                "latitude": 40,
                "longitude": -75,
                "utc_offset_seconds": 0,
                "hourly": hourly,
                "hourly_units": {
                    key: ("mm" if key == "precipitation" else "%") for key in fields
                },
            }
        ]
        with (
            patch("features.batches", return_value=[batch]),
            patch("features.gzip.open", return_value=io.StringIO(json.dumps(payload))),
        ):
            extract = era({})
        for h in (1, 23.5, 25):
            row = extract("A", start + timedelta(hours=h), [point] * 16, 260)
            self.assertEqual(row["total"], h)
            self.assertEqual(row["rain"], np.ceil(h))

    def test_gfs_rollover(self):
        start = datetime.fromisoformat("2016-01-01T16:00:00-08:00")
        with patch(
            "features.read_run",
            return_value=(np.array([40]), np.array([-75]), np.zeros((1, 1, 4))),
        ) as read:
            for minutes, lead in [(-1, 12), (0, 18)]:
                gfs("A", start + timedelta(minutes=minutes), [(40, -75)] * 16, 260)
                read.assert_called_with(start.date(), lead)
            with self.assertRaises(ValueError):
                gfs("A", start - timedelta(hours=4), [(40, -75)] * 16, 260)

    def test_inputs(self):
        row = pd.DataFrame([{key: 0 for key in INPUTS + TARGETS}])
        self.assertEqual(list(inputs(row)), INPUTS)
        with self.assertRaises(ValueError):
            inputs(row.assign(posts=42))

    def test_tracks(self):
        x = np.zeros((16, 4))
        x[1::5, 1] = [20, 10, 30]
        row = features(x, 270)
        self.assertEqual(row["low_barrier"], 10)
        self.assertEqual(row["near_low"], 10)
        self.assertEqual(row["far_low"], 0)
        for bad in [np.nan, -1, 101]:
            x[0, 1] = bad
            with self.assertRaises(ValueError):
                features(x, 270)

    def test_no_overlap(self):
        d = pd.DataFrame(
            [(c, i) for c in "AB" for i in range(180)], columns=["city", "day"]
        )
        for protocol in ["future", "cities"]:
            seen = []
            for a, b in splits(d, protocol):
                if protocol == "future":
                    self.assertLess(a.day.max(), b.day.min())
                else:
                    self.assertFalse(set(a.city) & set(b.city))
                seen.extend(b.index)
            self.assertEqual(len(set(seen)), len(seen))
            self.assertEqual(len(seen), 240 if protocol == "future" else 360)

    def test_tied_budget(self):
        d = pd.DataFrame(
            {"good": [1, 0, 0, 0], "residual": [1, 0, 0, 0], "cloud": [1, 1, 0, 0]}
        )
        self.assertEqual(metrics(d, "cloud")["precision"], 0.5)
        d.good = 0
        self.assertTrue(np.isnan(metrics(d, "cloud")["auc"]))


if __name__ == "__main__":
    unittest.main()
