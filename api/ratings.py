"""Write-only Vercel function. The static site has no storage credentials."""
import base64
from io import BytesIO
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sunset_model"))
from community import PREFIX, contribution, store

MAX_RATING = 200_000
MAX_ENCODED_PHOTO = 1024 * 1024  # 768 KiB JPEG, base64 encoded


def private_photo(payload):
    """Accept only a separately consented, bounded browser JPEG."""
    consent = payload.get("photoConsent", False)
    if consent is False and "photoJpeg" not in payload:
        return None
    encoded = payload.get("photoJpeg")
    if consent is not True or not isinstance(encoded, str) or len(encoded) > MAX_ENCODED_PHOTO:
        raise ValueError("Photo and consent must be supplied together")
    from PIL import Image
    try:
        raw = base64.b64decode(encoded, validate=True)
        with Image.open(BytesIO(raw), formats=["JPEG"]) as image:
            if max(image.size) > 1024 or image.mode not in ("RGB", "L"):
                raise ValueError("Unexpected photo dimensions or colour mode")
            # Rebuild from pixels only, dropping EXIF, thumbnails and comments.
            clean = Image.frombytes("RGB", image.size, image.convert("RGB").tobytes())
            output = BytesIO()
            clean.save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("Unreadable photo") from error


def app(environ, start_response):
    def respond(status, result):
        start_response(status, [("Content-Type", "application/json"), ("Cache-Control", "no-store")])
        return [json.dumps({"result": result}).encode()]

    if environ["REQUEST_METHOD"] != "POST":
        return respond("405 Method Not Allowed", "post_required")
    if environ.get("HTTP_SEC_FETCH_SITE", "same-origin") != "same-origin":
        return respond("403 Forbidden", "same_origin_required")
    if environ.get("CONTENT_TYPE", "").split(";")[0].strip() != "application/json":
        return respond("415 Unsupported Media Type", "json_required")
    try:
        size = int(environ.get("CONTENT_LENGTH") or 0)
        if not 0 < size <= MAX_RATING + MAX_ENCODED_PHOTO:
            return respond("413 Content Too Large", "invalid_size")
        payload = json.loads(environ["wsgi.input"].read(size))
        if size - len(payload.get("photoJpeg", "")) > MAX_RATING:
            return respond("413 Content Too Large", "invalid_size")
        path, body = contribution(payload)
        photo = private_photo(payload)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError, IndexError):
        return respond("400 Bad Request", "invalid_observation")

    try:
        store(path, body)
    except Exception as error:
        # Never log coordinates, request bodies, storage URLs or credentials.
        print("Rating storage failed", type(error).__name__, file=sys.stderr)
        return respond("503 Service Unavailable", "storage_unavailable")
    if photo is not None:
        # The same opaque ID and revision link both files. Daily evaluations
        # list only the JSON prefix and never need to fetch photo bytes.
        photo_path = "photos/v1/" + path.removeprefix(PREFIX).removesuffix(".json") + ".jpg"
        try:
            store(photo_path, photo, content_type="image/jpeg")
        except Exception as error:
            print("Photo storage failed", type(error).__name__, file=sys.stderr)
            return respond("503 Service Unavailable", "rating_only")
        return respond("200 OK", "shared_with_photo")
    return respond("200 OK", "shared")
