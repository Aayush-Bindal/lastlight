"""Authenticated daily Vercel Cron job for the private model comparison."""
import hmac
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sunset_model"))
from community import report, shared_entries, store


def app(environ, start_response):
    headers = [("Content-Type", "application/json"), ("Cache-Control", "no-store")]
    secret = os.environ.get("CRON_SECRET")
    auth = environ.get("HTTP_AUTHORIZATION", "")
    if (environ["REQUEST_METHOD"] != "GET" or not secret or
            not hmac.compare_digest(auth.encode(), f"Bearer {secret}".encode())):
        start_response("401 Unauthorized", headers)
        return [b'{"result":"unauthorized"}']
    summary = report(shared_entries())
    path = f"reports/{summary['version']}/{summary['as_of_ist'][:10]}.json"
    store(path, json.dumps(summary, allow_nan=False).encode())
    start_response("200 OK", headers)
    return [b'{"result":"evaluated"}']
