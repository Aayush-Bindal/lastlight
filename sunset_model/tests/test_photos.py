"""Exercise private uploads with in-memory fixtures. Never contact Blob."""
import base64
from io import BytesIO
import json
import unittest
from unittest.mock import patch

from .test_community import observation
from community import report
from api import ratings

try:
    from PIL import Image
except ImportError:
    Image = None


def submit(payload):
    body = json.dumps(payload).encode()
    env = dict(REQUEST_METHOD="POST", CONTENT_TYPE="application/json",
               CONTENT_LENGTH=str(len(body)), **{"wsgi.input": BytesIO(body)})
    status = []
    response = ratings.app(env, lambda code, headers: status.append(int(code.split()[0])))
    return status[0], json.loads(response[0])["result"]


def photo(size=(48, 32), fmt="JPEG"):
    buffer = BytesIO()
    image = Image.new("RGB", size, (202, 142, 108))
    exif = Image.Exif()
    exif[270] = "private camera details"
    image.save(buffer, fmt, exif=exif)
    return base64.b64encode(buffer.getvalue()).decode()


class PrivatePhotos(unittest.TestCase):
    @unittest.skipUnless(Image, "Install requirements.txt for JPEG tests")
    @patch.object(ratings, "store")
    def test_unpaired_submission(self, store):
        payload = observation(2)
        payload["entry"]["forecasts"] = []
        self.assertEqual(submit(dict(payload, consent=False))[0], 400)
        store.assert_not_called()
        self.assertEqual(submit(payload), (200, "shared"))
        self.assertEqual(store.call_count, 1)
        self.assertEqual(submit(dict(payload, photoConsent=True, photoJpeg=photo())), (200, "shared_with_photo"))
        self.assertEqual(store.call_count, 3)
        saved = json.loads(store.call_args_list[1].args[1])
        self.assertEqual(saved["forecasts"], [])
        self.assertTrue(saved["photoConsent"])
        self.assertEqual(store.call_args.kwargs["content_type"], "image/jpeg")

    @patch.object(ratings, "store")
    def test_distinct_consent(self, store):
        sample = observation(3)
        for extra in (dict(photoJpeg="AA=="), dict(photoConsent=True),
                      dict(photoJpeg="AA==", photoConsent=False),
                      dict(photoJpeg="AA==", photoConsent=1),
                      dict(photoJpeg="AA==", photoConsent=True, consent=False)):
            self.assertEqual(submit(dict(sample, **extra))[0], 400)
        self.assertEqual(submit(dict(sample, photoJpeg="x"*1_300_000))[0], 413)
        sample["entry"]["cloudMatch"] = "invalid"
        self.assertEqual(submit(sample)[0], 400)
        store.assert_not_called()

    @unittest.skipUnless(Image, "Install requirements.txt for JPEG tests")
    @patch.object(ratings, "store")
    def test_reject_unreadable_large_or_mislabeled_files(self, store):
        for jpeg in ("bad", "YWJj", photo((1025, 1)), photo(fmt="PNG"), photo()[:128]):
            payload = dict(observation(1), photoConsent=True, photoJpeg=jpeg)
            self.assertEqual(submit(payload)[0], 400)
        store.assert_not_called()

    @unittest.skipUnless(Image, "Install requirements.txt for JPEG tests")
    @patch.object(ratings, "store")
    def test_private_pair_metadata_and_retry(self, store):
        payload = dict(observation(1), photoConsent=True, photoJpeg=photo())
        payload["entry"].update(cloudMatch="more", skyType="both")
        store.side_effect = [None, OSError(), None, None]
        self.assertEqual(submit(payload), (503, "rating_only"))
        self.assertEqual(submit(payload), (200, "shared_with_photo"))
        first, second, retry, image = store.call_args_list
        self.assertEqual((first, second), (retry, image))
        path, raw = retry.args
        jpg_path, jpg = image.args
        self.assertEqual(jpg_path, path.replace("ratings/", "photos/").replace(".json", ".jpg"))
        self.assertEqual(image.kwargs["content_type"], "image/jpeg")
        self.assertNotIn(payload["id"], jpg_path)
        with Image.open(BytesIO(jpg)) as clean:
            self.assertEqual(clean.size, (48, 32))
            self.assertFalse(clean.getexif())
        self.assertNotIn(b"private camera details", jpg)
        self.assertNotIn(b"photoJpeg", raw)
        saved = json.loads(raw)
        self.assertIsNone(saved["photo"])
        self.assertEqual(report([("test", saved)])["cloud_reports"]["more"], 1)
