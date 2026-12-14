"""Synthetic labels and model inputs only."""
import json
import unittest
from benchmark import benchmark, diagnostics, ranking, review_page


def case(index, label, spread=.25):
    models = {"ecmwf_ifs": 36, "gfs_global": 45, "icon_global": 47}
    score = dict(index=index, v04_index=48, model_indices=models,
                 phases=[dict(minutes=t, index=index) for t in (-15, 0, 10)])
    data = {"models": {name: [dict(low=0, mid=spread if name == "icon_global" else 0,
                                    high=0)] for name in models}}
    return dict(site="private-site", day="private-date", y=label,
                diagnostics=diagnostics(score, data))


class Benchmark(unittest.TestCase):
    def test_ranking_and_single_class(self):
        self.assertIsNone(ranking([]))
        self.assertIsNone(ranking([(25, 1), (91, 1)]))
        self.assertEqual(ranking([(31, 1), (75, 1), (31, 0), (51, 0)]), .625)
        self.assertEqual(ranking([(42, 0), (42, 1)]), .5)

    def test_thresholds_and_cloud_disagreement(self):
        rows = [case(35.9, 1), case(36, 1), case(64.9, 0), case(65, 0),
                case(18, 0, .54), case(20, 0, .01)]
        result = benchmark(rows)
        stats = result["matched"]["v05"]
        self.assertEqual(stats["low_scored_good"], 1)
        self.assertEqual(stats["high_scored_ordinary"], 1)
        self.assertEqual(stats["bands"]["36_to_under_65"], dict(worthwhile=1, ordinary=1))
        self.assertEqual(result["low_score_review"]["layer_spread_at_least_25pp"],
                         dict(worthwhile=1, ordinary=1))
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(len(benchmark(rows, details=True)["cases"]), len(rows))

    def test_compare_only_like_for_like(self):
        missing_provider, missing_time = case(80, 0), case(20, 1)
        del missing_provider["diagnostics"]["scores"]["gfs_global"]
        del missing_time["diagnostics"]["phases"]["10"]
        result = benchmark([case(71, 1), missing_provider, missing_time])
        self.assertEqual(result["matched_evenings"], 1)
        self.assertEqual(result["all_v05"]["low_scored_good"], 1)
        self.assertEqual(result["all_v05"]["high_scored_ordinary"], 1)
        self.assertEqual(result["matched"]["v05"]["low_scored_good"], 0)
        self.assertEqual(result["matched"]["v05"]["high_scored_ordinary"], 0)
        self.assertIsNone(result["matched"]["v05"]["ranking_auc"])

    def test_private_report(self):
        event = case(31, 1)
        event.update(site="<private-site>")
        page = review_page(dict(source="replay", lead_minutes=180, **benchmark([event], details=True)))
        self.assertIn("&lt;private-site&gt;", page)
        self.assertIn("Worthwhile · Miss", page)
        self.assertIn("Ranking needs both", page)
        self.assertNotIn("<script", page)
