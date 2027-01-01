"""Anonymous, noncommercial Open-Meteo inputs with no fallback to observations."""
import json
import math
from urllib.error import HTTPError
from datetime import timedelta
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from http.client import HTTPException
from sky import UTC
from twilight import OFFSETS

LIVE = "https://api.open-meteo.com/v1/forecast"
PAST = "https://single-runs-api.open-meteo.com/v1/forecast"
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"
FIELDS = ["cloud_cover_low", "cloud_cover_mid", "cloud_cover_high",
          "relative_humidity_2m", "precipitation"]
PRESSURES = (925, 850, 700, 600, 500, 400, 300, 250, 200)
PROFILE_FIELDS = [f"{field}_{p}hPa" for p in PRESSURES for field in ("cloud_cover", "geopotential_height")]
CREDIT = ("Modified data from Open-Meteo.com (CC BY 4.0), ECMWF IFS / NOAA GFS / DWD ICON. "
          "Aerosols when available from Copernicus CAMS via Open-Meteo.")
ERRORS = (OSError, HTTPException, ValueError, KeyError, TypeError, IndexError, AttributeError)


def download(url, params):
    request = Request(url + "?" + urlencode(params), headers={"User-Agent": "SunsetIndiaResearch/0.5"})
    try:
        with urlopen(request, timeout=40) as response:
            return json.load(response)
    except HTTPError as exc:
        raw = exc.read(4096).decode("utf8", "replace")
        try:
            reason = json.loads(raw)["reason"]
        except (ValueError, KeyError, TypeError):
            reason = raw[:300] or str(exc)
        exc.msg = str(reason)
        raise


def at(hourly, field, stamp, upper=100, accumulation=False):
    # Work in UTC seconds. IST is off the hourly grid by 30 minutes.
    hour = stamp // 3600 * 3600
    frac = (stamp-hour)/3600
    times = hourly["time"]
    vals = hourly[field]

    def value(t):
        v = vals[times.index(t)]
        if type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= upper:
            raise ValueError("Missing or invalid " + field)
        return v

    if not frac:
        return value(hour)
    if accumulation:  # precipitation is the sum over the preceding hour
        return value(hour + 3600)
    # Preserve constant layers exactly, including the 100% cloud boundary.
    start, end = value(hour), value(hour+3600)
    return start if start == end else (1-frac)*start + frac*end


def parse(response, points, stamp, model):
    if not isinstance(response, list) or len(response) != len(points):
        raise ValueError("Incomplete set of forecast points")
    result = []
    for (lat, lon), part in zip(points, response):
        x, y = part["latitude"], part["longitude"]
        if not max(abs(x-lat), abs(y-lon)) <= .40:
            raise ValueError("Forecast grid differs from requested point")
        h = part["hourly"]
        def get(key, **kw):
            name = key if key in h else key + "_" + model
            return at(h, name, stamp, **kw)
        result.append(dict(low=get(FIELDS[0])/100, mid=get(FIELDS[1])/100,
                           high=get(FIELDS[2])/100, rh=get(FIELDS[3]),
                           rain=get(FIELDS[4], upper=1000, accumulation=True),
                           grid=[x, y]))
        if model == "gfs_global" and part.get("elevation") is not None:
            try:
                ground = part["elevation"]
                levels = [[(get(f"geopotential_height_{p}hPa", upper=20000)-ground)/1000,
                           get(f"cloud_cover_{p}hPa")/100] for p in PRESSURES]
                profile = [level for level in levels if level[0] > 0]
                if len(profile) >= 2 and all(a[0] < b[0] for a, b in zip(profile, profile[1:])):
                    result[-1].update(profile=profile, ground=ground/1000)
            except ERRORS:
                pass  # Keep the layer-only forecast when pressure data are incomplete.
    return result


def archive_run(asof):
    # Conservative lag assumption only. A hindcast is never a live prediction.
    limit = asof.astimezone(UTC) - timedelta(hours=7)
    return limit.replace(hour=limit.hour//6*6, minute=0, second=0, microsecond=0)


def weather_grid(params, points, fetch):
    run = params.get("run")
    try:
        return fetch(PAST if run else LIVE, params)
    except HTTPError as first:
        if not run or first.code != 400:
            raise
        payload = []
        for lat, lon in points[:6]:
            single = dict(params, latitude=lat, longitude=lon)
            try:
                part = fetch(PAST, single)
            except HTTPError as second:
                second.msg = f"batch {first}, single point {second.msg}"
                raise
            payload.append(part[0] if isinstance(part,list) else part)
        return payload


def parse_phase(payload, points, stamp, name, minutes, issues):
    """Drop incomplete side views as a pair, retaining the central forecast."""
    minimum = 6 if minutes else 4
    for size in (16, 6, 4):
        if not minimum <= size <= len(points):
            continue
        try:
            cells = parse(payload[:size], points[:size], stamp + minutes*60, name)
        except ERRORS:
            if size == minimum:
                raise
            continue
        if size < len(points):
            issues.append(f"{name} uses {size} central points at {minutes:+} min")
        return cells
    raise ValueError("Incomplete weather grid")


def retrieve(points, sunset, asof=None, fetch=download):
    stamp = int(sunset.timestamp())
    day = sunset.astimezone(UTC).date().isoformat()
    common = dict(start_date=day, end_date=day, timeformat="unixtime", timezone="GMT")
    query = dict(common, latitude=",".join(str(p[0]) for p in points),
                 longitude=",".join(str(p[1]) for p in points),
                 hourly=",".join(FIELDS), cell_selection="nearest")
    names = ["ecmwf_ifs", "gfs_global", "icon_global"]
    run = None
    if asof is not None:
        if asof >= sunset:
            raise ValueError("Forecast must precede sunset")
        run = archive_run(asof).strftime("%Y-%m-%dT%H:%M")
        if run < "2024-03-14":
            raise ValueError("Requested run predates IFS archive")
        if run < "2026-04-02":
            names = names[:1]
        query["run"] = run
        for field in ("start_date", "end_date", "timezone"):
            query.pop(field)
    models, issues, windows = {}, [], {}
    for name in names:
        try:
            params = dict(query, models=name)
            if name == "gfs_global":
                params["hourly"] = ",".join(FIELDS + PROFILE_FIELDS)
            try:
                payload = weather_grid(params, points, fetch)
            except HTTPError as error:
                if name != "gfs_global" or error.code != 400:
                    raise
                payload = weather_grid(dict(query, models=name), points, fetch)
            models[name] = parse_phase(payload, points, stamp, name, 0, issues)
            windows[name] = {}
            for t in OFFSETS:
                if t:
                    try:
                        windows[name][str(t)] = parse_phase(payload, points, stamp, name, t, issues)
                    except ERRORS:
                        issues.append(f"{name} lacks {t:+} min window")
        except ERRORS as error:
            issues.append(f"{name} unavailable ({error})")
    if not models:
        raise ValueError("No usable weather data. " + " | ".join(issues))
    aod = None
    if not run:
        try:
            air = fetch(AIR, dict(common, latitude=points[0][0], longitude=points[0][1],
                                  hourly="aerosol_optical_depth", domains="cams_global"))
            aod = at(air["hourly"], "aerosol_optical_depth", stamp, upper=10)
        except ERRORS as error:
            issues.append(f"Aerosols unavailable ({error})")
    else:
        issues.append("Historical replay assumes a 7h release lag and excludes aerosols")
    return dict(models=models, points=points, aod=aod, run_utc=run, warnings=issues, windows=windows)
