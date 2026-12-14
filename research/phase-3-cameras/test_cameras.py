import json
import unittest
from datetime import datetime, timedelta

import pandas as pd
from cameras import PACIFIC, camera_time, events, select
from forecast import issue
from pair import agreement
from review import read_votes, reviewer_agreement


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.asset = {
            "LocationCode": "SEKI",
            "AssetID": "a" * 36,
            "LocalTimeString": "5/18/2016 7:45 PM Pacific Daylight Time",
            "ImageCreateDateTime": "05/18/2016 06:45:00 PM",
        }

    def test_dst(self):
        self.assertEqual(camera_time(self.asset).hour, 19)
        with self.assertRaises(ValueError):
            camera_time(dict(self.asset, ImageCreateDateTime="05/18/2016 07:45:00 PM"))

    def test_once_only(self):
        t = datetime(2016, 5, 18, 19, 52, 30, tzinfo=PACIFIC)
        self.assertEqual(len(select([self.asset] * 2, "seki", t)), 1)
        self.assertEqual(select([self.asset], "seki", t + timedelta(hours=1)), [])
        with self.assertRaises(ValueError):
            select([self.asset], "yose", t)

    def test_lead_and_coverage(self):
        self.assertEqual(len(list(events())), 62)
        for _, d, t, _ in events():
            self.assertLessEqual(
                issue(d, t) + timedelta(hours=8), t - timedelta(hours=6)
            )
        with self.assertRaises(ValueError):
            issue(d, t - timedelta(hours=3))

    def test_ties(self):
        data = pd.DataFrame({"a": [1, 1, 2], "b": [1, 2, 2]})
        self.assertEqual(
            agreement(data, "a", ["b"]), {"days": 3, "pairs": 2, "b": 0.75}
        )

    def test_blind_import(self):
        def read(rate, key="foo"):
            payload = {
                "session": "5d7efc43-e951-4a28-93f3-ed495318173d",
                "answers": [{"code": key, "rating": rate}],
            }
            return read_votes(json.dumps(payload), [[{"code": "foo"}]])[1]

        self.assertEqual(read(None), {})
        self.assertEqual(read(4), {"foo": 4})
        for bad in (True, 0, -1, 6, "5"):
            with self.assertRaises(ValueError):
                read(bad)
        with self.assertRaises(ValueError):
            read(4, "other")

    def test_reviewers_weight_each_evening_once(self):
        self.assertIsNone(reviewer_agreement({})["worth_it_agreement"])
        report = reviewer_agreement({"a": [2, 3], "b": [2, 4, 5], "c": [1, 2, 3, 2]})
        self.assertEqual(report["eligible_evenings"], 2)
        self.assertAlmostEqual(report["worth_it_agreement"], (1 / 3 + 1) / 2)


if __name__ == "__main__":
    unittest.main()
