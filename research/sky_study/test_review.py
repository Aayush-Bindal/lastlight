import unittest
from uuid import uuid4

from .review import summary


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.layouts = [["A", "B", "C", "D"]]
        self.keys = {"A": ("town", "1"), "B": ("town", "2"), "D": ("town", "3")}
        self.models = {
            v: {
                name: score
                for name in (
                    "toward",
                    "away",
                    "local",
                    "rank",
                    "median",
                    "laion",
                    "nima",
                )
            }
            for v, score in zip(self.keys.values(), (0, 1, 1))
        }

    def session(self):
        return dict(
            study="sky-v1",
            consent=True,
            session=str(uuid4()),
            answers=[
                dict(id=k, peak=0, vote=v)
                for k, v in zip(
                    self.layouts[0], ["ordinary", "pretty", "ordinary", "skip"]
                )
            ],
        )

    def run_study(self, answers):
        return summary(answers, self.layouts, self.keys, self.models)

    def test_repeat(self):
        rows = [self.session() for _ in range(3)]
        self.assertEqual(self.run_study(rows[:2])["eligible"], 0)
        out = self.run_study(rows)
        self.assertEqual(out["eligible"], 2)
        self.assertEqual(out["skips"], 3)
        self.assertEqual(out["repeat_agreement"], 1)
        self.assertEqual(out["pair_agreement"]["median"], 1)

    def test_duplicate_and_invalid(self):
        x = self.session()
        with self.assertRaises(ValueError):
            self.run_study([x, x])
        for bad in [
            dict(x, consent=False),
            dict(x, answers=x["answers"][:-1]),
            dict(x, answers=x["answers"][::-1]),
        ]:
            with self.assertRaises(ValueError):
                self.run_study([bad])
