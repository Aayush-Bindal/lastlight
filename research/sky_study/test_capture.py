import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import capture, trial


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.events = trial.schedule(date(2027, 1, 2), 1)
        self.key = next(iter(self.events))
        self.event = self.events[self.key]
        self.cut = self.event - trial.LEAD
        self.now = self.cut - timedelta(minutes=5)
        self.packet = {
            "issued": self.now.timestamp() * 1000,
            "adjusted": 65,
            "result": {
                "data": {"models": {"gfs_global": [{}] * 16}},
                "point": list(capture.SITES[self.key[0]]),
                "index": 64.9,
                "version": capture.VERSION,
                "kind": "live",
                "day": str(self.key[1]),
                "time": self.event.timestamp() * 1000,
                "fetchedAt": self.now.timestamp() * 1000,
            },
        }

    def test_rejects_late_replayed_or_partial_forecasts(self):
        def check():
            return capture.pair(self.key, self.event, self.packet, "stamp", self.now)

        with self.assertRaises(ValueError):
            capture.pair(
                self.key,
                self.event,
                self.packet,
                "stamp",
                self.cut + timedelta(seconds=1),
            )
        self.packet["result"]["kind"] = "replay"
        with self.assertRaises(ValueError):
            check()
        self.packet["result"]["kind"] = "live"
        self.packet["result"]["data"]["models"]["gfs_global"].pop()
        with self.assertRaises(ValueError):
            check()

    def test_record_once_and_verify(self):
        with (
            TemporaryDirectory() as temp,
            patch.object(capture, "fetch", return_value=self.packet) as fetch,
            patch.object(capture, "now", return_value=self.now),
        ):
            folder = Path(temp) / "panel"
            trial.setup(folder, self.events)
            capture.capture(folder, self.events, self.key)
            rows = list(trial.read(folder, "predictions"))
            self.assertEqual(
                trial.seals(folder, self.events, rows, self.cut, False), {self.key}
            )
            self.assertEqual(
                trial.predictions(rows, self.events)[self.key],
                {"live": (False, None), "candidate": (True, None)},
            )
            with self.assertRaises(ValueError):
                capture.capture(folder, self.events, self.key)
            fetch.assert_called_once()
