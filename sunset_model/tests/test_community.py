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
    def test_observation_without_forecast_cannot_change_another_visitors_comparison(self):
        payload = observation(1)
        paired = json.loads(contribution(payload)[1])
        payload["entry"].update(forecasts=[], stars=1)
        unpaired = json.loads(contribution(payload)[1])
        self.assertTrue(unpaired["consent"])
        self.assertFalse(unpaired["photoConsent"])
        records = [("first", paired), ("other", unpaired)]
        summary = report(records)
        self.assertEqual(summary["ratings"], 2)
        self.assertEqual(summary["ratings_without_forecast"], 1)
        self.assertEqual(summary["comparisons"], report(records[:1])["comparisons"])
        self.assertEqual(report(records[1:])["comparisons"]["latest"]["evenings"], 0)
        payload["entry"]["cloudMatch"] = "more"
        with self.assertRaises(ValueError):
            contribution(payload)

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
        self.assertEqual(section["benchmark"]["evenings"], 10)
        self.assertEqual(section["benchmark"]["matched_evenings"], 0)
        self.assertNotIn("cases", section["benchmark"])
        self.assertEqual(section["paired"]["overall"]["events"], 10)
        self.assertEqual(section["paired"]["saved_v05"]["events"], 10)
        self.assertIn("brier_reduction_v04_to_v05", section)
        self.assertEqual(section["later_dates"]["train"], 8)
        self.assertEqual(section["later_dates"]["test"], 2)
        self.assertEqual(section["later_dates"]["test_from"], "2025-12-09")
        self.assertIn("brier_reduction_candidate", section)
        self.assertEqual(result["comparisons"]["45"]["evenings"], 0)
        self.assertNotIn("28.614", json.dumps(result))

    def test_previous_release_keeps_its_original_score(self):
        payload = observation(2)
        snapshot = payload["entry"]["forecasts"][0]
        target, bearing = sunset(date.fromisoformat(snapshot["day"]), *snapshot["point"])
        scores = forecast(snapshot["data"], target, bearing, 180)
        snapshot["version"] = "india-0.4"
        self.assertNotEqual(snapshot["index"], scores["v04_index"])
        with self.assertRaises(ValueError):
            contribution(payload)
        snapshot["index"] = scores["v04_index"]
        _, body = contribution(payload)
        old = json.loads(body)
        self.assertEqual(old["forecasts"][0]["index"], scores["v04_index"])
        section = report([("history", old)])["comparisons"]["180"]
        self.assertEqual(section["paired"]["overall"]["rescored_v04"], 1)
        self.assertIsNone(section["paired"]["saved_v05"])
        self.assertIn("brier_reduction_v04_to_v05", section)
        # Tied times favour the current version and still count only once.
        section = report([("history",old),("current",observation(2)["entry"])])["comparisons"]["180"]
        self.assertEqual(section["paired"]["overall"]["events"], 1)
        self.assertEqual(section["paired"]["saved_v05"]["events"], 1)

    def test_icon_only_still_compares_v04_with_v05(self):
        payload = observation(2)
        data = payload["entry"]["forecasts"][0]["data"]
        for field in ("windows", "models"):
            data[field]["icon_global"] = data[field].pop("ecmwf_ifs")
        _, body = contribution(payload)
        section = report([("icon",json.loads(body))])["comparisons"]["180"]
        self.assertIn("brier_reduction_v04_to_v05", section)
        self.assertNotIn("brier_reduction_v03_to_v04", section)

    def test_only_validated_data_survives(self):
        payload = observation(0)
        payload["entry"]["private"] = "not for storage"
        payload["entry"]["forecasts"][0]["data"]["extra"] = "not for storage"
        _, body = contribution(payload)
        self.assertNotIn(b"not for storage", body)
        payload["entry"]["forecasts"][0]["index"] = 0
        with self.assertRaises(ValueError):
            contribution(payload)
