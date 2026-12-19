import unittest
from datetime import datetime, timedelta, timezone

import numpy as np
from pyproj import Proj

from .archive import choose, eligible, stamps
from .forecast import illumination, peak, trajectory
from .satellite import X, Y, motion, sample, scan_angles
from .visibility import corrected


class SatelliteTests(unittest.TestCase):
    def test_visibility_uses_same_gap_for_both_directions(self):
        p = {"motion": {"score": 0.8}, "opposite": {"score": 0.4}}
        for gap in (0, 0.25, 1):
            r = corrected({"predictions": p, "cloud_fraction": 1 - gap})
            self.assertAlmostEqual(r["visible"], gap * 0.8)
            self.assertAlmostEqual(r["visible_reverse"], gap * 0.4)
            self.assertAlmostEqual(r["open_only"], gap)

    def test_cutoff(self):
        k = "OR_ABI-L2-ACHAC-M6_G18_s20251820201190_e20251820203563_c20251820206325.nc"
        t = datetime(2025, 7, 1, 2, 11, 32, 500000, tzinfo=timezone.utc)
        self.assertEqual(stamps(k)[2], t - timedelta(minutes=5))
        self.assertFalse(eligible([k], t - timedelta(microseconds=1)))
        self.assertTrue(eligible([k], t))
        self.assertFalse(eligible([k], t + timedelta(hours=1)))
        slots = {t + timedelta(minutes=i): i for i in [0, 10, 20, 30]}
        self.assertEqual(choose([slots, slots]), [[10, 10], [20, 20], [30, 30]])
        del slots[t + timedelta(minutes=10)]
        self.assertFalse(choose([slots, slots]))

    def test_parallax(self):
        attrs = dict(
            semi_major_axis=np.array([6378137.0]),
            semi_minor_axis=np.array([6356752.31414]),
            sweep_angle_axis=b"x",
            perspective_point_height=np.array([35786023.0]),
            longitude_of_projection_origin=np.array([-137.0]),
        )
        proj = Proj(proj="geos", h=35786023, lon_0=-137, sweep="x")
        ground = scan_angles(-123, 49, 0, attrs)
        self.assertTrue(
            np.allclose(np.array(ground) * 35786023, proj(-123, 49), atol=0.1)
        )
        self.assertGreater(scan_angles(-123, 49, 10000, attrs)[1], ground[1])

    def test_displacement(self):
        cloud = ((X > 0) & (Y > -20) & (Y < 40)).astype(float)
        fields = [
            np.roll(np.stack([cloud, 8 * cloud]), (i, -i), axis=(1, 2))
            for i in range(3)
        ]
        self.assertEqual(motion(fields)[:2], (-4, 4))
        self.assertTrue(
            np.isnan(sample(fields[0], np.array([500]), np.array([0]))).all()
        )
        self.assertIsNone(motion([np.full_like(fields[0], np.nan)] * 3))

    def test_obstruction_and_direction(self):
        clear = np.zeros((2, *X.shape))
        lit = clear.copy()
        lit[:, 100, 96] = [1, 5]
        dark = lit.copy()
        # Keep blockers beyond the 64 km patch area so they cannot add lit patches.
        dark[:, 90:111, 60:80] = np.array([1, 12])[:, None, None]

        def score(g):
            return illumination(g, 1.5 * np.pi, 0, (0, 0))

        self.assertGreater(score(lit), score(dark))
        self.assertGreater(score(dark), score(clear))
        self.assertIsNone(peak(np.zeros(11))["peak"])
        self.assertIsNone(peak(np.array([np.nan])))
        full = np.ones_like(lit)
        full[1] = 8
        self.assertTrue(
            np.allclose(
                trajectory(full, 50, 250, 60, (0, 0)),
                trajectory(full, 50, 70, 60, (0, 0)),
            )
        )
