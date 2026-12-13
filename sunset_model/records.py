"""Local, append-only forecast records. Ratings are stored separately."""
import csv
import json
import time
import sqlite3
from datetime import date, datetime, timedelta
from sky import IST, VERSION, coordinates, sunset, sample_points
from twilight import forecast
from weather import retrieve
from benchmark import diagnostics


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS forecasts(
        id INTEGER PRIMARY KEY, site TEXT, day TEXT, version TEXT, kind TEXT,
        saved INTEGER, asof INTEGER, target INTEGER, payload TEXT,
        UNIQUE(site,day,version,kind,asof));
    CREATE TABLE IF NOT EXISTS ratings(
        site TEXT, day TEXT, observer TEXT, stars INTEGER CHECK(stars BETWEEN 1 AND 5),
        PRIMARY KEY(site,day,observer));
    """)
    return db


def site_key(site):
    lat, lon = coordinates(site)
    return f"{lat:.4f},{lon:.4f}"


def record(db, site, day=None, replay_lead=None, *, get=retrieve,
           clock=lambda: datetime.now(IST)):
    now = clock()
    lat, lon = coordinates(site)
    key = site_key(site)
    automatic = day is None
    day = day or now.date()
    target, bearing = sunset(day, lat, lon)
    if automatic and target <= now:
        day += timedelta(days=1)
        target, bearing = sunset(day, lat, lon)
    if replay_lead is not None:
        if automatic or target >= now or not 1 <= replay_lead <= 1440:
            raise ValueError("Replay needs a past evening and 1-1440 minutes of lead")
        asof = target-timedelta(minutes=replay_lead)
        kind = "replay"
    else:
        if target <= now or target-now > timedelta(days=2):
            raise ValueError("Use a near-future sunset or replay a past evening")
        kind, asof = "live", now
    prev = db.execute("""SELECT * FROM forecasts WHERE site=? AND day=? AND version=?
        AND kind=? AND asof<=? ORDER BY asof DESC LIMIT 1""",
        (key, day.isoformat(), VERSION, kind, int(asof.timestamp()))).fetchone()
    if prev:
        age = asof.timestamp()-prev["asof"]
        # Allow one fresh snapshot as sunset gets close.
        last_hour = target-now <= timedelta(hours=1) and prev["target"]-prev["asof"] > 3600
        cached = json.loads(prev["payload"])
        ttl = 900 if cached["data"].get("aod") is None else 10800
        if (kind=="replay" and age==0) or (kind=="live" and age<ttl and not last_hour):
            return cached, True
    points = sample_points(lat, lon, bearing, wide=True)
    data = get(points, target, asof if kind == "replay" else None)
    saved = clock()
    if kind == "live":
        asof = saved
        if asof >= target:
            raise ValueError("Sunset passed during retrieval, skipping this record")
    lead = (target-asof).total_seconds()/60
    score = forecast(data,target,bearing,lead)
    item = dict(version=VERSION, kind=kind, site=key, day=day.isoformat(),
                sunset=target.isoformat(), bearing=bearing, lead_minutes=round(lead,2),
                asof=asof.isoformat(), saved=saved.isoformat(), data=data, **score)
    with db:
        db.execute("""INSERT INTO forecasts(site,day,version,kind,saved,asof,target,payload)
            VALUES (?,?,?,?,?,?,?,?)""", (key, day.isoformat(), VERSION, kind,
            int(saved.timestamp()), int(asof.timestamp()), int(target.timestamp()),
            json.dumps(item, allow_nan=False)))
    return item, False


def rate(db, site, day, stars, observer="self", now=None):
    if sunset(day, *coordinates(site))[0] >= (now or datetime.now(IST)):
        raise ValueError("Only rate a sunset after it happens")
    if stars not in range(1,6) or not observer.strip():
        raise ValueError("Use 1-5 stars and a distinct anonymous observer ID")
    with db:
        db.execute("INSERT INTO ratings VALUES (?,?,?,?)",
                   (site_key(site), day.isoformat(), observer.strip(), stars))


def import_ratings(db, path, now=None):
    """Validate before commit. Identical rows are safe to import twice."""
    now = now or datetime.now(IST)
    added = 0
    with path.open(encoding="utf-8-sig", newline="") as file, db:
        reader = csv.DictReader(file)
        if reader.fieldnames != ["site","day","stars","observer"]:
            raise ValueError("Expected CSV columns site,day,stars,observer")
        for i, row in enumerate(reader, 2):
            try:
                if None in row or None in row.values():
                    raise ValueError("Wrong number of fields, quote coordinates")
                site = row["site"].strip().lower()
                day = date.fromisoformat(row["day"].strip())
                stars = int(row["stars"])
                obs = row["observer"].strip()
                if sunset(day,*coordinates(site))[0] >= now or not 1 <= stars <= 5 or not obs:
                    raise ValueError("Expected a past sunset, 1-5 stars and anonymous ID")
                key = (site_key(site), day.isoformat(), obs)
                old = db.execute("SELECT stars FROM ratings WHERE site=? AND day=? AND observer=?",key).fetchone()
                if old and old[0] != stars:
                    raise ValueError("Conflicting rating for the same observer and sunset")
                if not old:
                    db.execute("INSERT INTO ratings VALUES (?,?,?,?)", (*key,stars))
                    added += 1
            except ValueError as err:
                raise ValueError(f"CSV row {i} ({err})") from err
    return added


def backfill(db, lead, limit, get=retrieve):
    """Bounded, opt-in replay. Skip exact matches and leave live snapshots untouched."""
    if not 1 <= limit <= 40 or not 1 <= lead <= 1440:
        raise ValueError("Use 1-40 events per batch and lead of 1-1440 minutes")
    missing = db.execute("""SELECT DISTINCT r.site,r.day FROM ratings r
        WHERE NOT EXISTS (SELECT 1 FROM forecasts f WHERE f.site=r.site AND f.day=r.day
        AND f.version=? AND f.kind='replay' AND f.target-f.asof=?)
        ORDER BY r.day DESC,r.site LIMIT ?""", (VERSION,lead*60,limit)).fetchall()
    added, failures = 0, []
    for index, row in enumerate(missing):
        if index:
            time.sleep(1.5)
        try:
            record(db, row["site"], date.fromisoformat(row["day"]), lead, get=get)
            added += 1
        except ValueError as err:
            failures.append(f"{row['site']} {row['day']} {err}")
            if len(failures) >= 3:
                break
    return added, failures


def dataset(db, lead=180, kind="live", *, compare_haze=False, include_v04=False, diagnose=False):
    # For a T-3h decision choose the most recent snapshot already available at T-3h.
    # Ignore stale (>3h earlier) snapshots, exact ties among people and unobserved days.
    # The community overview also includes forecasts outside the fixed lead windows.
    earliest, latest = (0, 3*86400) if lead is None else (
        60*lead, 60*(lead + (0 if kind == "replay" else min(lead, 180))))
    votes = db.execute("""SELECT site,day,sum(CASE WHEN stars>=4 THEN 1 ELSE -1 END) vote
                          FROM ratings GROUP BY site,day""")
    rows = []
    for v in votes:
        if not v["vote"]:
            continue
        snap = db.execute("""SELECT payload FROM forecasts WHERE site=? AND day=?
            AND version IN (?, ?) AND kind=? AND target-asof BETWEEN ? AND ?
            ORDER BY asof DESC, version DESC LIMIT 1""",
            (v["site"], v["day"], VERSION, "india-0.4" if include_v04 else VERSION,
             kind, earliest, latest)).fetchone()
        if snap:
            item = json.loads(snap["payload"])
            # Re-score the same pre-sunset inputs in memory. Never overwrite
            # the saved forecast or count two versions as two evenings.
            score = item if item["version"] == VERSION else forecast(
                item["data"], datetime.fromisoformat(item["sunset"]), item["bearing"], item["lead_minutes"])
            row = dict(site=v["site"], day=v["day"], f=score["features"], mode=score["mode"],
                       saved_version=item["version"], y=int(v["vote"]>0))
            if diagnose:
                row["diagnostics"] = diagnostics(score, item["data"])
            if compare_haze and kind == "live" and item["data"].get("aod") is not None:
                fixed = forecast(dict(item["data"], aod=None), datetime.fromisoformat(item["sunset"]),
                                 item["bearing"], item["lead_minutes"])
                row["fixed_haze"] = fixed["features"]
            rows.append(row)
    return rows
