import unittest
from io import BytesIO
from unittest.mock import patch

import numpy as np
import pandas as pd
from images import describe, pixels
from judge import METHODS, compare, fit, fold, predict, sensitivity
from PIL import Image
from vision import ENCODER_SHA, embeddings, fit_ranker, prepare


class JudgeTests(unittest.TestCase):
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
