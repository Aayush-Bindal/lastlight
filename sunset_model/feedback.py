"""Import opt-in Saanjh observations. Rebuild training features from weather only."""
from datetime import date, datetime
import json
from math import ceil

from records import site_key
from sky import IST, WIDE_VERSIONS, sample_points, sunset
from twilight import forecast


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounded(value, low, high):
    require(type(value) in (float, int) and low <= value <= high, "Invalid numeric value")
    return value


def checked_cells(cells, points, sizes, allow_profile):
    require(isinstance(cells, list) and len(cells) in sizes, "Invalid cloud path length")
    result = []
    for cell, point in zip(cells, points):
        grid = cell["grid"]
        require(isinstance(grid, list) and len(grid) == 2, "Invalid weather grid")
        for value, expected in zip(grid, point):
            bounded(value, expected - .400001, expected + .400001)
        result.append(dict(grid=grid, rain=bounded(cell["rain"], 0, 1000),
                           rh=bounded(cell["rh"], 0, 100),
                           **{k: bounded(cell[k], 0, 1) for k in ("low", "mid", "high")}))
        if "profile" in cell:
            levels = cell["profile"]
            require(allow_profile and isinstance(levels, list) and 2 <= len(levels) <= 9,
                    "Invalid pressure profile")
            previous = 0
            for level in levels:
                require(isinstance(level, list) and len(level) == 2, "Invalid cloud level")
                height = bounded(level[0], 0, 21)
                require(height > previous, "Cloud levels must be ordered by altitude")
                previous = height
                bounded(level[1], 0, 1)
            result[-1].update(profile=levels, ground=bounded(cell["ground"], -1, 9))
    return result


def checked_weather(snapshot, points):
    raw = snapshot["data"]
    require(isinstance(raw, dict) and raw.get("run_utc") is None and
            raw["points"] == [list(p) for p in points], "Unexpected weather source or path")
    models, windows = {}, {}
    require(isinstance(raw["models"], dict) and isinstance(raw["windows"], dict) and
            raw["models"] and set(raw["models"]) == set(raw["windows"]), "Incomplete weather")
    wide = snapshot["version"] in WIDE_VERSIONS
    providers = ("ecmwf_ifs", "gfs_global", "icon_global") if wide else ("ecmwf_ifs", "gfs_global")
    sizes = (6, 16) if wide else (6,)
    for name, cells in raw["models"].items():
        require(name in providers, "Unknown provider")
        allow_profile = snapshot["version"] != "india-0.2" and name == "gfs_global"
        models[name] = checked_cells(cells, points, (4,) + sizes, allow_profile)
        phases = raw["windows"][name]
        require(isinstance(phases, dict) and set(phases) <= {"-15", "10"}, "Invalid phase")
        windows[name] = {k: checked_cells(v, points, sizes, allow_profile) for k, v in phases.items()}
    aod = raw["aod"]
    if aod is not None:
        bounded(aod, 0, 10)
    warnings = snapshot["warnings"]
    require(isinstance(warnings, list) and all(isinstance(w, str) for w in warnings), "Invalid warnings")
    return dict(models=models, windows=windows, points=points, aod=aod, warnings=warnings, run_utc=None)


def save_forecast(db, snapshot, site, day, point, target, bearing):
    stamp = int(target.timestamp())
    version = snapshot["version"]
    require(version in ("india-0.2", "india-0.3", *WIDE_VERSIONS) and snapshot["kind"] == "live" and
            snapshot.get("run") is None and snapshot["day"] == day and
            snapshot["point"] == point and snapshot["time"] == stamp * 1000,
            "Expected a matching live forecast")
    fetched = bounded(snapshot["fetchedAt"], (stamp - 3*86400)*1000, stamp*1000 - 1)
    # Round forward so a late response never qualifies for an earlier decision.
    asof = ceil(fetched / 1000)
    when = datetime.fromtimestamp(asof, IST).isoformat()
    data = checked_weather(snapshot, sample_points(*point, bearing, wide=version in WIDE_VERSIONS))
    lead = (stamp - asof) / 60
    score = forecast(data, target, bearing, lead, version=version)
    require(abs(score["index"] - bounded(snapshot["index"], 0, 100)) <= .101,
            "Saved score does not match the weather inputs")
    item = dict(version=version, kind="live", site=site, day=day, source="browser",
                sunset=target.isoformat(), bearing=bearing, lead_minutes=round(lead, 2),
                asof=when, saved=when, data=data, **score)
    return db.execute("""INSERT INTO forecasts(site,day,version,kind,saved,asof,target,payload)
        VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(site,day,version,kind,asof) DO NOTHING""",
        (site, day, version, "live", asof, asof, stamp, json.dumps(item, allow_nan=False))).rowcount


def import_feedback(db, bundle, observer, now=None):
    observer = observer.strip()
    require(observer and isinstance(bundle, dict) and bundle.get("format") == "saanjh-observations-1"
            and isinstance(bundle.get("entries"), list), "Expected a Saanjh export and observer code")
    latest = (now or datetime.now(IST)).timestamp() * 1000
    added = saved = 0
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS observation_details(
            site TEXT, day TEXT, observer TEXT, observed_ms INTEGER, sky TEXT,
            warm_fraction REAL, saturation REAL, PRIMARY KEY(site,day,observer))""")
        for entry in bundle["entries"]:
            point = entry["point"]
            require(isinstance(point, list) and len(point) == 2, "Expected latitude and longitude")
            bounded(point[0], 6, 38)
            bounded(point[1], 67, 98)
            site = site_key(f"{point[0]},{point[1]}")
            day = date.fromisoformat(entry["day"])
            target, bearing = sunset(day, *point)
            observed = bounded(entry["observedAt"], target.timestamp()*1000, latest)
            key = site, day.isoformat(), observer
            stars = entry["stars"]
            require(type(stars) is int and 1 <= stars <= 5, "Expected 1-5 stars")
            sky = entry["skyType"]
            require(sky in ("unsure", "clouds", "overhead", "both", "horizon", "muted"), "Invalid sky description")
            warm = saturation = None
            photo = entry["photo"]
            if photo is not None:
                require(isinstance(photo, dict) and set(photo) == {"warmFraction", "meanSaturation"},
                        "Only colour summaries are accepted")
                warm = bounded(photo["warmFraction"], 0, 1)
                saturation = bounded(photo["meanSaturation"], 0, 1)
            old = db.execute("SELECT stars FROM ratings WHERE site=? AND day=? AND observer=?", key).fetchone()
            require(not old or old[0] == stars, "Conflicting rating for the same observer and sunset")
            if not old:
                db.execute("INSERT INTO ratings VALUES (?,?,?,?)", (*key, stars))
                added += 1
            db.execute("""INSERT INTO observation_details VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(site,day,observer) DO UPDATE SET observed_ms=excluded.observed_ms,
                sky=excluded.sky, warm_fraction=excluded.warm_fraction, saturation=excluded.saturation
                WHERE excluded.observed_ms > observation_details.observed_ms""",
                (*key, observed, sky, warm, saturation))
            snapshots = entry["forecasts"]
            require(isinstance(snapshots, list) and len(snapshots) <= 4, "Invalid forecast history")
            for snapshot in snapshots:
                saved += save_forecast(db, snapshot, site, key[1], point, target, bearing)
    return added, saved
