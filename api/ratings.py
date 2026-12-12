"""Write-only Vercel function. The static site has no storage credentials."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sunset_model"))
from community import contribution, store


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
        if not 0 < size <= 200_000:
            return respond("413 Content Too Large", "invalid_size")
        payload = json.loads(environ["wsgi.input"].read(size))
        path, body = contribution(payload)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError, IndexError):
        return respond("400 Bad Request", "invalid_observation")

    try:
        store(path, body)
    except Exception as error:
        # Never log coordinates, request bodies, storage URLs or credentials.
        print("Rating storage failed", type(error).__name__, file=sys.stderr)
        return respond("503 Service Unavailable", "storage_unavailable")
    return respond("200 OK", "shared")
