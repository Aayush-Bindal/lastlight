"""Synthetic location-days for the private evaluation pipeline."""
from datetime import date, timedelta
import json
import unittest

from community import contribution, report
from sky import VERSION, sample_points, sunset
from twilight import forecast


def observation(number):
    point = [28.614, 77.209]
    day = date(2025, 12, 1) + timedelta(days=number)
    target, bearing = sunset(day, *point)
    stamp = int(target.timestamp()) * 1000
    points = [list(p) for p in sample_points(*point, bearing, wide=True)]
    cells = [dict(grid=p, low=0.05, mid=0.1, high=0.7, rh=60, rain=0) for p in points]
    data = dict(points=points, models={"ecmwf_ifs":cells}, aod=.2,
                windows={"ecmwf_ifs":{"-15":cells, "10":cells}})
    score = forecast(data, target, bearing, 180)
    snapshot = dict(point=point, day=day.isoformat(), time=stamp, fetchedAt=stamp-180*60000-123,
                    version=VERSION, kind="live", index=score["index"], warnings=[], data=data)
    entry = dict(day=day.isoformat(), point=point, observedAt=stamp+60000, stars=5 if number%2 else 2,
                 skyType="unsure", photo=None, forecasts=[snapshot])
    return dict(id=f"{number:032x}", consent=True, entry=entry)


class Community(unittest.TestCase):
    def test_date_split_and_paired_comparisons(self):
        records = []
        for n in range(10):
            payload = observation(n)
            path, body = contribution(payload)
            entry = json.loads(body)
            self.assertEqual(entry["forecasts"][0]["fetchedAt"], payload["entry"]["forecasts"][0]["fetchedAt"])
            records.append((path, entry))
        # One extra voter at the same site does not create another evaluation event.
        records.append(("other", records[0][1]))
        result = report(records)
        self.assertEqual(result["ratings"], 11)
        section = result["comparisons"]["180"]
        self.assertEqual(section["paired"]["overall"]["events"], 10)
        self.assertEqual(section["later_dates"]["train"], 8)
        self.assertEqual(section["later_dates"]["test"], 2)
        self.assertEqual(section["later_dates"]["test_from"], "2025-12-09")
        self.assertIn("brier_reduction_candidate", section)
        self.assertEqual(result["comparisons"]["45"]["evenings"], 0)
        self.assertNotIn("28.614", json.dumps(result))

    def test_only_validated_data_survives(self):
        payload = observation(0)
        payload["entry"]["private"] = "not for storage"
        payload["entry"]["forecasts"][0]["data"]["extra"] = "not for storage"
        _, body = contribution(payload)
        self.assertNotIn(b"not for storage", body)
        payload["entry"]["forecasts"][0]["index"] = 0
        with self.assertRaises(ValueError):
            contribution(payload)
