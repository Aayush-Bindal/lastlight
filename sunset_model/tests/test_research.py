"""Research tools must keep satellite gaps and photo ratings out of forecast inputs."""
from types import SimpleNamespace
import unittest

from photo_references import candidates, evaluate_photos, observation_reviews, review_page
from records import connect
from research.benchmarks.satellite import legend, sample


class ResearchTests(unittest.TestCase):
    def test_satellite_bins(self):
        scale = legend("""<ColorMaps><ColorMap title="Ice"><Entries>
            <ColorMapEntry rgb="0,1,2" transparent="false" sourceValue="[100,200)" value="[1,2)"/>
            <ColorMapEntry rgb="99,99,99" transparent="true" nodata="true"/>
            </Entries></ColorMap></ColorMaps>""")
        self.assertEqual(len(scale), 1)
        pixels = {(0, 0): (0, 1, 2, 255), (1, 0): (0, 1, 2, 0), (0, 1): (9, 9, 9, 255)}
        image = SimpleNamespace(width=2, height=2, getpixel=pixels.__getitem__)
        bounds = (75, 28, 77, 30)
        self.assertEqual(sample(image, scale, bounds, (29.5, 75.5)), dict(interval="[1,2)", layer="Ice"))
        self.assertIn("missing", sample(image, scale, bounds, (29.5, 76.5)))
        self.assertIn("missing", sample(image, scale, bounds, (28.5, 75.5)))

    def test_evening_ava_votes(self):
        titles = {"1": "Sunset", "2": "Dawn", "3": "Morning or evening?", "4": "Forest"}
        votes = [f"1 {key} 10 0 0 0 40 0 0 0 0 0 0 0 959" for key in titles]
        found = list(candidates(votes, titles))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["rating"], 4.2)
        self.assertEqual(found[0]["votes"], 50)

    def test_reference_review(self):
        pool = [dict(image_id=i, photo=(i/10, .5), votes=50, rating=i+1) for i in range(6)]
        # For six photos the five neighbours are exactly the leave-one-out baseline.
        metrics = evaluate_photos(pool)
        self.assertEqual(metrics["mean_absolute_error"], metrics["baseline_error"])
        db = connect(":memory:")
        self.addCleanup(db.close)
        forecasts = [dict(site="A", day="2025-01-01", f={"base": .3}, y=1)]
        self.assertEqual(observation_reviews(db, forecasts, pool), [])
        db.execute("CREATE TABLE observation_details(site,day,warm_fraction,saturation)")
        db.executemany("INSERT INTO observation_details VALUES ('A','2025-01-01',?,?)",
                       [(.1, .4), (.3, .6), (None, None)])
        reviews = observation_reviews(db, forecasts, pool)
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0]["matches"][0]["image_id"], 2)
        self.assertEqual(reviews[0]["score"], 30)
        self.assertIn("30.0/100", review_page(pool, reviews, 180))
        self.assertEqual(forecasts[0]["f"], {"base": .3})
