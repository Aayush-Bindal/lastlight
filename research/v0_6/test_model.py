import unittest
from datetime import UTC, date, datetime

import numpy as np
import pandas as pd
from model import features, field, fit, predict
from predict import snapshot
from replay import blocks
from sky import sample_points, sunset
from temporal import temporal_features
from transfer import blocked
from weather import FIELDS


class WeatherTests(unittest.TestCase):
    def setUp(self):
        self.x = np.random.default_rng(25).uniform(size=(40, 16, 3))

    def test_valid_fields_and_limits(self):
        for bad in (
            self.x[:, :6],
            self.x[:, :, :2],
            self.x * 100,
            -self.x,
            self.x * np.nan,
        ):
            with self.assertRaises(ValueError):
                features(bad)
        with self.assertRaises(ValueError):
            field([{"low": 0, "mid": 0.3}] * 16)
        x = features(np.stack([np.zeros((16, 3)), np.ones((16, 3))]))
        self.assertTrue(np.isfinite(x).all().all())
        self.assertEqual(x.open_mean.tolist(), [1, 0])
        self.assertEqual(x.lit_edge_mean.tolist(), [0, 0])

    def test_symmetry_and_paths(self):
        swap = np.r_[0:6, 11:16, 6:11]
        np.testing.assert_allclose(features(self.x), features(self.x[:, swap]))
        x = np.zeros((2, 16, 3))
        x[:, 1:3, 2] = 1
        x[0, 3, 0] = 1
        x[1, 8, 0] = 1
        # Equal layer totals, different alignment of upper cloud and the gap.
        self.assertEqual(features(x).lit_edge_best.tolist(), [0, 1])

    def test_forecast_interpolation(self):
        x = temporal_features(
            np.zeros((3, 16, 3)), np.ones((3, 16, 3)), np.array([9, 12, 15])
        )
        self.assertEqual(x.high.tolist(), [0, 0.5, 1])
        self.assertEqual(x.delta_low.tolist(), [1, 1, 1])
        with self.assertRaises(ValueError):
            temporal_features(self.x, self.x, np.zeros(40))

    def test_hourly_replay_uses_the_selected_run(self):
        cycle = datetime(2026, 12, 9, tzinfo=UTC)
        hourly = {k: list(range(24)) for k in FIELDS[:3]}
        hourly["time"] = [int(cycle.timestamp()) + 3600 * i for i in range(24)]
        part = {
            "latitude": 30,
            "longitude": 76,
            "utc_offset_seconds": 0,
            "hourly": hourly,
            "hourly_units": {k: "%" for k in FIELDS[:3]},
        }
        points = [(30, 76)] * 16
        early, late = blocks([part] * 16, points, cycle)
        np.testing.assert_allclose(early, 0.09)
        np.testing.assert_allclose(late, 0.15)
        hourly[FIELDS[0]][12] = None
        with self.assertRaises(ValueError):
            blocks([part] * 16, points, cycle)
        hourly[FIELDS[0]][12] = 12
        hourly["time"][12] += 86400
        with self.assertRaises(ValueError):
            blocks([part] * 16, points, cycle)

    def test_joint_holdout(self):
        data = pd.DataFrame({"city": ["A", "B"] * 6, "day": np.repeat(np.arange(6), 2)})
        for a, b in blocked(data):
            self.assertFalse(set(data.city[a]) & set(data.city[b]))
            self.assertLess(data.day[a].max(), data.day[b].min())
            self.assertEqual(b.sum(), 2)

    def test_excludes_legacy_and_metadata(self):
        x = features(self.x)
        y = pd.DataFrame(
            {
                "city": ["a"] * 20 + ["b"] * 20,
                "good": [0, 1] * 20,
                "residual": np.arange(40),
                "v05": 0.4,
            }
        )
        first = fit(x, y, seeds=[9])
        second = fit(
            x, y.assign(v05=0, day="ignored", residual=y.residual * 5), seeds=[9]
        )
        out = predict(first, x)
        np.testing.assert_allclose(out, predict(second, x))
        self.assertTrue(((out >= 0) & (out <= 1)).all().all())
        np.testing.assert_allclose(out.saanjh, (out.order + out.event) / 2)
        with self.assertRaises(ValueError):
            predict(first, x.assign(good=1))

    def test_snapshot(self):
        day = "2026-12-09"
        loc = (30.34, 76.387)
        _, bearing = sunset(date.fromisoformat(day), *loc)
        cells = [{"low": 0.3, "mid": 0.4, "high": 0.5, "rh": 20}] * 16
        payload = {
            "points": sample_points(*loc, bearing, wide=True),
            "models": {"gfs_global": cells},
        }
        np.testing.assert_allclose(
            snapshot({"data": payload, "day": day})[2][0], [0.3, 0.4, 0.5]
        )
        for bad in [None, "2026-06-01"]:
            with self.assertRaises(ValueError):
                snapshot(payload, bad)
        with self.assertRaises(ValueError):
            snapshot({"data": payload, "day": day}, "2026-12-10")
        with self.assertRaises(ValueError):
            snapshot(dict(payload, models={"icon_global": cells}), day)


if __name__ == "__main__":
    unittest.main()
