import unittest
from io import BytesIO
from unittest.mock import patch

import numpy as np
import pandas as pd
from images import describe, pixels
from colour_check import mean_heat
from judge import METHODS, compare, fit, fold, predict, sensitivity
from PIL import Image
from range_judge import band, calibrate, rating, score, train
from vision import ENCODER_SHA, embeddings, fit_ranker, prepare


class JudgeTests(unittest.TestCase):
    def test_recover_mean_heat_from_crop_statistics(self):
        rng = np.random.default_rng(33)
        for rgb in ([50, 55, 80], [230, 110, 150], [65, 20, 10]):
            image = (rng.random((96, 128, 3)) * 15 + rgb) / 255
            r, g, b = image[6:42, 6:-6].mean((0, 1)) * 255
            peak = max(r, g, b)
            expected = max(0, r - (g + b) / 2) / (40 + peak) * min(1, peak / 100)
            self.assertAlmostEqual(mean_heat(pd.Series(describe(image))), expected)

    def test_scale_is_independent_of_other_photos(self):
        curve = calibrate([1, 2, 3, 4], [0, 0.3, 0.7, 1])
        values = rating(curve, np.arange(-3, 9))
        self.assertTrue((np.diff(values) > 0).all())
        self.assertTrue((values > 0).all() and (values < 100).all())
        self.assertEqual(
            [
                band(0, 0.8, 0),
                band(30, 0.25, 0.01),
                band(40, 0.1, 0.1),
                band(60, 0.01, 0.2),
                band(78, 0, 0.4),
                band(100, 0, 1),
            ],
            [
                "very poor",
                "muted",
                "ordinary",
                "beautiful",
                "exceptional",
                "exceptional",
            ],
        )
        for invalid in [[1, 1], [1, np.nan]]:
            with self.assertRaises(ValueError):
                calibrate(invalid, [0, 1])

    def test_outer_labels_do_not_change_reference(self):
        rng = np.random.default_rng(12)
        x = rng.normal(size=(32, 4))
        rows = pd.DataFrame(
            {
                "name": range(32),
                "camera": np.arange(32) // 4,
                "fold": np.arange(32) // 8,
                "twilight": 0.9,
                "beauty": rng.random(32),
            }
        )
        held, bundle = train(rows, x)
        other = rows.copy()
        other.loc[other.fold == 0, "beauty"] = 0
        changed, _ = train(other, x)
        for k in [
            "vision",
            "scene",
            "scene_rating",
            "vision_rating",
            "poor_estimate",
            "exceptional_estimate",
        ]:
            np.testing.assert_allclose(held[k][:8], changed[k][:8])
        np.testing.assert_allclose(score(bundle, x)[1][:1], score(bundle, x[:1])[1])
        other.loc[0, "fold"] = 2
        with self.assertRaises(ValueError):
            train(other, x)

    def test_embedding_cache_aligns_frames_and_rejects_mismatches(self):
        cache = BytesIO()
        features = np.eye(2, 512)
        np.savez(cache, names=["b", "a"], features=features, encoder=ENCODER_SHA)
        with patch("vision.CACHE", cache):
            cache.seek(0)
            np.testing.assert_array_equal(embeddings(["a", "b"]), features[::-1])
            cache.seek(0)
            with self.assertRaises(ValueError):
                embeddings(["a", "c"])

    def test_per_camera_and_pair_weighting(self):
        rows = pd.DataFrame(
            {
                "camera": ["a"] * 5 + ["b"] * 2 + ["c"],
                "fold": [0] * 5 + [1] * 3,
                "beauty": [0, 1, 2, 3, 4, 1, 0, 3],
                "rank": range(8),
                "vision": list(reversed(range(8))),
            }
        )
        checks = sensitivity(rows)
        self.assertEqual(checks["at_least_ten_pairs"]["rank"], 1)
        self.assertEqual(checks["by_fold"]["1"]["vision"], 1)
        self.assertEqual(checks["pair_weighted"]["cameras"], 2)
        self.assertAlmostEqual(checks["pair_weighted"]["vision"], 1 / 11)

    def test_vision_uses_within_camera_differences(self):
        # A training fold retains gaps in the original row indices.
        rows = pd.DataFrame(
            {
                "camera": ["a", "a", "b", "b"],
                "beauty": [0.2, 0.4, 0.5, 0.6],
                "twilight": [0.3, 0.8, 0.6, 0.95],
            },
            index=[1, 3, 7, 9],
        )
        vectors = np.array([[1, 0], [2, 0], [1, 5], [2, 5]])
        model = fit_ranker(rows, vectors)
        shifted = rows.assign(beauty=rows.beauty + [0.3, 0.3, -0.1, -0.1])
        np.testing.assert_allclose(
            model.coef_, fit_ranker(shifted, vectors).coef_, atol=1e-12
        )
        self.assertGreater(model.coef_[0], 0)
        self.assertAlmostEqual(model.coef_[1], 0)
        scores = predict({"vision": model}, rows, vectors)["vision"]
        np.testing.assert_allclose(scores, model.predict(vectors))
        with self.assertRaises(ValueError):
            predict({"vision": model}, rows, vectors[:-1])

    def test_pixels_only(self):
        stream = BytesIO()
        Image.new("RGB", (200, 200), (240, 150, 80)).save(stream, "JPEG")
        frame = prepare(stream.getvalue())
        self.assertEqual(frame.shape, (3, 224, 224))
        self.assertTrue(np.isfinite(frame).all())
        row = describe(pixels(stream.getvalue()))
        self.assertEqual(row["warm"], 1)
        self.assertEqual(row["bottom_warm"], 1)
        self.assertEqual(len(row), 42)
        self.assertFalse(set(row) & {"camera", "day", "weather", "beauty", "twilight"})

    def test_comparisons(self):
        df = pd.DataFrame({k: [0, 0, 1] for k in METHODS})
        df["beauty"] = [0, 1, 1]
        count, rates = compare(df, 0)
        self.assertEqual(count, 2)
        self.assertTrue((rates == 0.75).all())
        self.assertEqual(compare(df, 1), (0, None))

    def test_no_metadata_effect(self):
        rows = []
        for cam in ["a", "b", "c"]:
            for i in range(8):
                stream = BytesIO()
                Image.new("RGB", (80, 80), (i * 28, 70, 48)).save(stream, "JPEG")
                rows.append(
                    dict(
                        camera=cam, beauty=i / 8, **describe(pixels(stream.getvalue()))
                    )
                )
        x = pd.DataFrame(rows)
        models = fit(x)
        ref = predict(models, x)
        changed = predict(models, x.assign(camera="other", beauty=-5, twilight=42))
        for key in ref:
            self.assertTrue((ref[key] == changed[key]).all())
        self.assertTrue(all(0 <= fold(s) < 5 for s in x.camera))


if __name__ == "__main__":
    unittest.main()
