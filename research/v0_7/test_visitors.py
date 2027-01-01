"""Synthetic private feedback. These tests never connect to Vercel."""

import base64
import json
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

from .visitors import colour, evaluate, validate

# isort: split
from community import contribution

from sunset_model.tests.test_community import observation
from sunset_model.tests.test_photos import photo as upload


def photo(**kwargs):
    # The browser sends base64. The private store holds decoded bytes.
    return base64.b64decode(upload(**kwargs))


def submission(day, *, share_photo=False, paired=True, gfs=True):
    raw = observation(day)
    raw["photoConsent"] = share_photo
    if not paired:
        raw["entry"]["forecasts"] = []
    elif gfs:
        data = raw["entry"]["forecasts"][0]["data"]
        for k in ("models", "windows"):
            data[k]["gfs_global"] = data[k].pop("ecmwf_ifs")
    return json.loads(contribution(raw)[1])


def scorer(payloads, mapping):
    return {
        "adjusted_score": [80.0] * len(payloads),
        "original_percentile": [90.0] * len(payloads),
    }


class VisitorChecks(TestCase):
    def test_rescore_older_forecast_without_labelling_it_as_issued_v05(self):
        old = submission(2)
        _, _, original = validate(old)
        old["forecasts"][0].update(version="india-0.4", index=original["v04_index"])
        latest = submission(3)
        result = evaluate([("a", old), ("b", latest)], {}, score=scorer)
        self.assertEqual(result["paired_evenings"], 2)
        self.assertEqual(result["issued_v05"], 1)
        self.assertEqual(result["issued_v05_worthwhile"], 1)
        self.assertEqual(
            result["comparison_at_65"]["v05"]["average_score"],
            round((original["index"] + latest["forecasts"][0]["index"]) / 2, 1),
        )
        self.assertEqual(result["comparison_at_65"]["adjusted_score"]["false_high"], 1)
        self.assertEqual(result["issued_v05_only_at_65"]["adjusted_score"]["false_high"], 0)

    def test_new_revision_without_photo_consent_cannot_reuse_earlier_image(self):
        original = submission(3, share_photo=True)
        revision = dict(
            original, observedAt=original["observedAt"] + 1000, photoConsent=False
        )
        load = Mock(return_value=photo())
        result = evaluate([("same-id", revision)], {}, load_photo=load, score=scorer)
        load.assert_not_called()
        self.assertEqual(result["photo_review"]["evenings"], 0)
        self.assertEqual(result["paired_evenings"], 1)

    def test_no_consent_no_reads(self):
        record = submission(2, share_photo=True)
        load = Mock()
        score = Mock()
        result = evaluate(
            [
                ("a", dict(record, consent=False)),
                ("b", dict(record, consent=1)),
                ("c", dict(record, photoConsent=1, forecasts=[])),
            ],
            {},
            load_photo=load,
            score=score,
        )
        load.assert_not_called()
        score.assert_not_called()
        self.assertEqual(result["submissions"]["excluded_consent"], 2)

    def test_private_photo_is_optional_and_linked_to_exact_revision(self):
        entry = submission(3, share_photo=True)
        load = Mock(return_value=photo())
        outcome = evaluate([("private-id", entry)], {}, load_photo=load, score=scorer)
        load.assert_called_once_with("private-id", entry["observedAt"])
        self.assertEqual(outcome["photo_review"]["evenings"], 1)
        self.assertEqual(
            outcome["comparison_at_80"]["adjusted_score"]["high_correct"], 1
        )
        for secret in (
            "private-id",
            "2025-12",
            str(entry["point"][0]),
            str(entry["observedAt"]),
        ):
            self.assertNotIn(secret, json.dumps(outcome))
        failed = evaluate(
            [("private-id", entry)],
            {},
            load_photo=Mock(side_effect=OSError("hidden")),
            score=scorer,
        )
        self.assertEqual(failed["submissions"]["photo_unavailable"], 1)
        self.assertEqual(failed["comparison_at_80"], outcome["comparison_at_80"])

    def test_no_cross_visitor_pairing_or_double_count(self):
        entry = submission(4)
        unpaired = dict(entry, forecasts=[], stars=5, photoConsent=True)
        records = [
            ("a", entry),
            ("b", unpaired),
            ("c", deepcopy(entry)),
            ("d", submission(5, gfs=False)),
        ]
        score = Mock(side_effect=scorer)
        result = evaluate(
            records, {}, load_photo=Mock(return_value=photo()), score=score
        )
        self.assertEqual(result["paired_evenings"], 1)
        self.assertEqual(result["paired_worthwhile"], 0)
        self.assertEqual(result["submissions"]["no_full_gfs"], 1)
        self.assertEqual(result["submissions"]["unpaired"], 1)
        self.assertEqual(result["photo_review"]["evenings"], 1)
        self.assertEqual(result["submissions"]["photo_with_forecast"], 0)
        self.assertEqual(result["comparison_at_80"]["adjusted_score"]["false_high"], 1)
        self.assertEqual(len(score.call_args.args[0]), 1)
        tie = evaluate([("a", entry), ("b", dict(entry, stars=4))], {}, score=scorer)
        self.assertEqual(tie["submissions"]["paired_ties"], 1)
        self.assertFalse(tie["comparison_at_80"])
        with self.assertRaises(ValueError):
            evaluate([("a", entry), ("a", entry)], {}, score=scorer)

    def test_bad_or_late_forecast_is_excluded(self):
        entry = submission(4, share_photo=True)
        f = entry["forecasts"][0]
        f["fetchedAt"] = f["time"]
        load = Mock()
        result = evaluate([("a", entry)], {}, load_photo=load)
        self.assertEqual(result["submissions"]["invalid"], 1)
        load.assert_not_called()

    def test_photo_metrics(self):
        self.assertEqual(colour(photo())["warm_fraction"], 1)
        with self.assertRaises(ValueError):
            colour(photo(size=(1025, 4)))
        with self.assertRaises(OSError):
            colour(photo(fmt="PNG"))
