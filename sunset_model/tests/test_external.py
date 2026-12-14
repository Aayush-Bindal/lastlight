"""Offline fixtures. No real images, ratings or API calls required."""
from datetime import date, datetime, timedelta
import unittest
from zoneinfo import ZoneInfoNotFoundError

from research.benchmarks.brown_study import agreement, sample, select
from sky import UTC, sample_points
from research.benchmarks.stanford_benchmark import CUTOFF, hours, paired_blocks, score_evening, shadow, stats, summarize
from research.benchmarks.stanford_data import HOURLY, geometry, grid, validate


class HistoricalWeather(unittest.TestCase):
    def test_local_evening_and_utc_rollover(self):
        day = date(2016, 5, 31)
        try:
            target, _, points = geometry("Los_Angeles", day)
        except ZoneInfoNotFoundError:
            self.skipTest("Install tzdata for US local times")
        self.assertEqual(target.date(), day)
        self.assertEqual(target.utcoffset(), timedelta(hours=-7))
        self.assertEqual(target.astimezone(UTC).date(), day + timedelta(days=1))
        self.assertEqual(len(points), 16)

    def test_lookup_cross_midnight_and_second_day(self):
        t = datetime(2016, 1, 1, 23, 58, tzinfo=UTC)
        first, last = t.date(), t.date()+timedelta(days=1)
        point = (41.02, -75.13)
        base = int(t.replace(hour=0, minute=0).timestamp())
        hourly = dict(time=[base+i*3600 for i in range(48)], low=list(range(48)))
        lookup = {(grid(point), day): hourly for day in (first, last)}
        self.assertEqual(hours(lookup, point, int(t.timestamp()))["hourly"]["low"], [23, 24, 25])
        self.assertEqual(hours(lookup, point, int(t.timestamp())+7200)["hourly"]["low"], [25, 26, 27])

    def test_exact_grid_and_interpolation_at_full_cloud(self):
        t = datetime.fromtimestamp(1454882642, UTC)
        start = int(t.replace(hour=0, minute=0, second=0).timestamp())
        points = sample_points(42.36, -71.06, 248, wide=True)
        records = []
        for p in points:
            lat, lon = grid(p)
            hourly = {k: [0 if k == "precipitation" else 100]*24 for k in HOURLY}
            hourly["time"] = list(range(start, start+86400, 3600))
            records.append(dict(latitude=lat, longitude=lon, hourly=hourly, utc_offset_seconds=0,
                                hourly_units={k:"mm" if k == "precipitation" else "%" for k in HOURLY}))
        validate(records, t.date(), t.date(), list(map(grid, points)))
        scores = score_evening(t, 248, points, records)
        self.assertLessEqual(scores["v05"], scores["clear45"])
        records[0]["hourly"]["cloud_cover_low"][21] = 101
        with self.assertRaises(ValueError):
            score_evening(t, 248, points, records)
        records[0]["longitude"] += .25
        with self.assertRaises(ValueError):
            validate(records, t.date(), t.date(), list(map(grid, points)))

    def test_challenger_changes_direct_term_before_maximum(self):
        frames = [dict(glow=.30, score=.31), dict(glow=0, score=.28)]
        self.assertEqual(shadow(frames, .30), 30.1)
        self.assertEqual(shadow(frames, .45), 38.9)


class HistoricalMetrics(unittest.TestCase):
    def test_budget_and_ties(self):
        group = stats([(25, 1), (25, 0), (15, 0), (15, 0)])
        self.assertAlmostEqual(group["precision"], .5)
        self.assertAlmostEqual(group["recall"], .3)
        self.assertEqual(group["auc"], .8333)

    def test_macro_excludes_single_class_only_for_undefined_metrics(self):
        rows = [dict(city=c, day=CUTOFF+timedelta(days=i), label=y, v05=i, clear45=i)
                for c, labels in (("a", [0, 1]), ("b", [0, 0])) for i,y in enumerate(labels)]
        result = summarize(rows, ("v05", "clear45"))["macro"]["v05"]
        self.assertEqual(result["auc_cities"], 1)
        self.assertEqual(result["precision_cities"], 2)
        self.assertEqual(result["precision"], .5)
        self.assertEqual(paired_blocks(rows, 8)["auc"], [0., 0.])

    def test_same_camera_only_and_confidence_filters(self):
        rows = {name: dict(beautiful=y, glowing=x, colorful=1., clouds=0., sunrisesunset=1.)
                for name, x, y in (("a/1", 0, 0), ("a/2", 1, 1), ("a/3", 1, 1),
                                   ("b/1", 1, 0), ("b/2", 0, 1), ("b/3", 0, 0))}
        del rows["b/3"]["clouds"]
        groups = select(rows)
        self.assertEqual(len(list(sample(groups))), 2)
        result = agreement(rows, groups, ("glowing", "clouds"))
        self.assertEqual(result["pairs"], 3)
        self.assertEqual(result["agreement"], {"glowing": .5, "clouds": .5})
