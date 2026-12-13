"""Validate opt-in reports and evaluate private community data in memory."""
from contextlib import closing
from datetime import date, datetime
import hashlib
import json
import re

from feedback import import_feedback, require
from benchmark import benchmark
from learn import audit_scores, compare
from records import connect, dataset
from sky import IST, VERSION, WIDE_VERSIONS

PREFIX = "ratings/v1/"


def bundle(entry):
    return {"format": "saanjh-observations-1", "entries": [entry]}


def contribution(payload, now=None):
    """Rebuild a single observation with only the validated weather fields."""
    require(payload["consent"] is True, "Consent required")
    token = payload["id"]
    require(re.fullmatch(r"[0-9a-f]{32}", token), "Invalid contribution ID")
    entry = payload["entry"]
    require(entry["photo"] is None and type(entry["observedAt"]) is int, "Invalid observation")
    require(entry.get("cloudMatch") in (None, "yes", "more", "less", "unsure"), "Invalid cloud report")
    require(date.fromisoformat(entry["day"]).isoformat() == entry["day"], "Invalid date")
    snapshots = entry["forecasts"]
    require(isinstance(snapshots, list) and len(snapshots) <= 4, "Invalid forecast history")
    require(snapshots or entry.get("cloudMatch") is None, "Cloud comparison requires a forecast")
    for snapshot in snapshots:
        require(snapshot["version"] in WIDE_VERSIONS and snapshot["warnings"] == [], "Unexpected forecast")
        require(type(snapshot["fetchedAt"]) is int, "Invalid fetch time")
    with closing(connect(":memory:")) as db:
        import_feedback(db, bundle(entry), "local", now)
        clean = {key: entry[key] for key in ("point", "day", "observedAt", "stars", "skyType")}
        if entry.get("cloudMatch") is not None:
            clean["cloudMatch"] = entry["cloudMatch"]
        clean.update(photo=None, forecasts=[], consent=True, photoConsent=payload.get("photoConsent") is True)
        for row in db.execute("SELECT payload, asof, target FROM forecasts ORDER BY asof DESC"):
            item = json.loads(row["payload"])
            original = next(s for s in snapshots if s["version"] == item["version"]
                            and (s["fetchedAt"] + 999)//1000 == row["asof"])
            clean["forecasts"].append(dict(
                version=item["version"], kind="live", point=entry["point"], day=entry["day"],
                time=row["target"]*1000, fetchedAt=original["fetchedAt"],
                index=item["index"], warnings=[], data=item["data"]))
    # Independent random identifier per location/evening. Retries reuse the same
    # path. A delayed upload cannot replace a later, explicitly shared edit.
    observer = hashlib.sha256(token.encode()).hexdigest()
    path = f"{PREFIX}{observer}/{entry['observedAt']}.json"
    return path, json.dumps(clean, allow_nan=False).encode()


def store(path, body, *, content_type="application/json"):
    from vercel.blob import sync as blob
    blob.put_blob(path, body, access="private", content_type=content_type,
                  add_random_suffix=False, allow_overwrite=True)


def shared_entries():
    from vercel.blob import sync as blob
    latest = {}
    for item in blob.query_blobs(prefix=PREFIX):
        observer, revision = item.pathname.removeprefix(PREFIX).split("/")
        stamp = int(revision.removesuffix(".json"))
        if observer not in latest or stamp > latest[observer][0]:
            latest[observer] = (stamp, item.pathname)
    for observer, (_, path) in latest.items():
        yield observer, json.loads(blob.get_blob(path, access="private").body)


def report(entries):
    with closing(connect(":memory:")) as db:
        count = unpaired = 0
        cloud_reports = {k: 0 for k in ("yes", "more", "less", "unsure")}
        for observer, entry in entries:
            count += 1
            # A different visitor may have forecast the same place and date.
            # Never join an unpaired rating to that visitor's forecast.
            if not entry["forecasts"]:
                unpaired += 1
                continue
            import_feedback(db, bundle(entry), observer)
            if entry.get("cloudMatch") in cloud_reports:
                cloud_reports[entry["cloudMatch"]] += 1
        result = {"ratings": count, "ratings_without_forecast": unpaired,
                  "version": VERSION, "as_of_ist": datetime.now(IST).isoformat(),
                  "cloud_reports": cloud_reports, "comparisons": {}}
        for lead in (None, 45, 180, 360):
            rows = dataset(db, lead, compare_haze=True, include_v04=True, diagnose=True)
            section = {"evenings": len(rows), "dates": len({r["day"] for r in rows})}
            section["benchmark"] = benchmark(rows)
            result["comparisons"][str(lead or "latest")] = section
            try:
                audit = audit_scores(rows)
                audit.pop("sites")  # Keep location-level information out of the report.
                section["paired"] = audit
                paired = audit["overall"]
                section["brier_reduction_v04_to_v05"] = round(
                    paired["v04"]["brier"] - paired["v05"]["brier"], 5)
                previous = audit["with_ecmwf_or_gfs"] or paired
                if "v03" in previous:
                    section["brier_reduction_v03_to_v04"] = round(
                        previous["v03"]["brier"] - previous["v04"]["brier"], 5)
            except ValueError as error:
                section["paired_pending"] = str(error)
            try:
                later = compare(rows)
                section["later_dates"] = later
                section["brier_reduction_candidate"] = round(
                    later["prior"]["brier"] - later["candidate"]["brier"], 5)
            except ValueError as error:
                section["training_pending"] = str(error)
        return result


if __name__ == "__main__":
    print(json.dumps(report(shared_entries()), indent=2))
