import unittest
from io import BytesIO

import pandas as pd
from images import describe, pixels
from judge import METHODS, compare, fit, fold, predict
from PIL import Image


class JudgeTests(unittest.TestCase):
    def test_pixels_only(self):
        stream = BytesIO()
        Image.new("RGB", (200, 200), (240, 150, 80)).save(stream, "JPEG")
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
