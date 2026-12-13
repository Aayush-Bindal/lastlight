"""India sunset geometry and an uncalibrated weather-only baseline."""
from datetime import date, datetime, timedelta, timezone
from math import acos, asin, atan2, cos, degrees, radians, sin, sqrt, tan, tau
from statistics import mean

IST = timezone(timedelta(hours=5, minutes=30))
UTC = timezone.utc
VERSION = "india-0.5"
WIDE_VERSIONS = ("india-0.4", VERSION)
DISTANCES = (0, 25, 75, 150, 250, 350)
EARTH_RADIUS_KM = 6371.0
# Reference sites span different seasons, coasts, mountains and plains.
SITES = {
    "patiala": (30.340, 76.387), "new-delhi": (28.614, 77.209),
    "srinagar": (34.084, 74.797), "jaipur": (26.912, 75.787),
    "bhopal": (23.260, 77.413), "mumbai": (19.076, 72.878),
    "kochi": (9.932, 76.267), "bengaluru": (12.972, 77.595),
    "chennai": (13.083, 80.271), "kolkata": (22.573, 88.364),
    "guwahati": (26.145, 91.736), "port-blair": (11.623, 92.726)
}


def coordinates(site):
    if site in SITES:
        return SITES[site]
    lat, lon = map(float, site.split(","))
    if not (6 <= lat <= 38 and 67 <= lon <= 98):
        raise ValueError("Use a location in the India pilot area, latitude,longitude")
    return round(lat, 4), round(lon, 4)


def sunset(day, lat, lon):
    """NOAA fractional year approximation, unobstructed horizon."""
    days = (date(day.year + 1, 1, 1) - date(day.year, 1, 1)).days
    g = tau * (day.timetuple().tm_yday - 1) / days
    eq = 229.18 * (.000075 + .001868*cos(g) - .032077*sin(g)
                   - .014615*cos(2*g) - .040849*sin(2*g))
    dec = (.006918 - .399912*cos(g) + .070257*sin(g) - .006758*cos(2*g)
           + .000907*sin(2*g) - .002697*cos(3*g) + .00148*sin(3*g))
    p = radians(lat)
    ha = acos((cos(radians(90.833)) - sin(p)*sin(dec)) / (cos(p)*cos(dec)))
    bearing = 180 + degrees(atan2(sin(ha), cos(ha)*sin(p) - tan(dec)*cos(p)))
    minutes = 720 - 4*lon - eq + 4*degrees(ha)
    t = datetime(day.year, day.month, day.day, tzinfo=UTC) + timedelta(seconds=round(60*minutes))
    return t.astimezone(IST), round(bearing, 2)


def sample_points(lat, lon, bearing, wide=False):
    """Central path followed by parallel paths 25 km left and right."""
    points = [(lat, lon)]
    p = radians(lat)
    for side in ((0, -25, 25) if wide else (0,)):
        for km in DISTANCES[1:]:
            b = radians(bearing) + atan2(side, km)
            d = sqrt(km**2 + side**2) / EARTH_RADIUS_KM
            q = asin(sin(p)*cos(d) + cos(p)*sin(d)*cos(b))
            dl = atan2(sin(b)*sin(d)*cos(p), cos(d)-sin(p)*sin(q))
            points.append((round(degrees(q), 4), round(lon+degrees(dl), 4)))
    return points


def clip(x):
    return min(1., max(0., x))


def score_one(local, path, aod=None):
    """Cloud fractions in [0,1]. Empirical hypotheses, not radiative transfer."""
    if len(path) != 3:
        raise ValueError("All three sunward points are required")
    for p in [local, *path]:
        if not all(0 <= p[k] <= 1 for k in ("low", "mid", "high")):
            raise ValueError("Invalid cloud fraction")
    low, mid, high = (local[k] for k in ("low", "mid", "high"))
    # Local mid/high cloud can catch colour even if total cover is very high.
    canvas = 1 - (1 - high) * (1 - .8*mid)
    blocks = [max(.94*p["low"], .72*p["mid"], .20*p["high"]) for p in path]
    gap = 1 - .55*max(blocks) - .45*mean(blocks)
    rain = clip(local["rain"]/2)
    moist = clip((local["rh"] - 85)/15)
    haze = clip((aod-.25)/1.25) if aod is not None else .25
    local_light = (1-.77*low) * (1-.36*rain) * (1-.12*moist) * (1-.44*haze)
    light = gap * local_light
    glow = light * (.20 + .80*sqrt(canvas))
    clear = light * (.60 - .18*canvas)
    return dict(low=low, mid=mid, high=high, gap=gap, rain=rain, moist=moist,
                haze=haze, no_aod=float(aod is None), glow=glow, clear=clear,
                base=max(glow, clear),
                no_path=local_light*max(.20+.80*sqrt(canvas), .60-.18*canvas))


def combine(models, aod, day, lead):
    """Evaluate weather models independently before averaging their scores."""
    if not models:
        raise ValueError("No usable forecast")
    individual = {k: score_one(v[0], v[1:], aod) for k, v in models.items()}
    f = {k: mean(m[k] for m in individual.values()) for k in next(iter(individual.values()))}
    values = [m["base"] for m in individual.values()]
    phase = tau * (day.timetuple().tm_yday-1) / 365.25
    f.update(spread=max(values)-min(values), single=float(len(values)==1),
             season_sin=sin(phase), season_cos=cos(phase),
             lead=clip(lead/720))
    score = round(f["base"]*100, 1)
    verdict = "promising" if score >= 65 else "possible" if score >= 36 else "muted"
    if f["spread"] >= .25 and max(values) >= .60:
        verdict = "mixed forecasts - worth checking"
    reasons = []
    if f["gap"] < .55:
        reasons.append("cloud in the direction of sunset")
    if f["low"] > .60:
        reasons.append("extensive low cloud overhead")
    if f["haze"] >= .55:
        reasons.append("substantial aerosol load")
    if f["rain"] > .35:
        reasons.append("rain around sunset")
    if f["gap"] >= .65 and max(f["mid"], f["high"]) >= .40:
        reasons.append("mid or high clouds with a relatively open sunward path")
    if max(f["mid"], f["high"]) < .15:
        reasons.append("little cloud to catch colour")
    if f["spread"] >= .25:
        reasons.append("weather models disagree")
    return dict(index=score, verdict=verdict, reasons=reasons,
                model_indices={k: round(100*m["base"], 1) for k, m in individual.items()},
                features=f)
