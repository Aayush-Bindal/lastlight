"""Experimental multi-height illumination estimates. Distances and heights in km."""
from math import asin, atan2, cos, sin, sqrt, radians, degrees
from statistics import mean
from sky import DISTANCES, EARTH_RADIUS_KM, VERSION, clip, combine

OFFSETS = (-15,0,10)


def elevation(lat, bearing, minutes):
    # Rotate the sunset direction around the celestial pole in local ENU.
    p, b, a = map(radians, (lat, bearing, -.833))
    east, north, up = cos(a)*sin(b), cos(a)*cos(b), sin(a)
    theta = radians(minutes*.25)
    return degrees(asin(up*cos(theta) + cos(p)*east*sin(theta)
                        + sin(p)*(north*cos(p)+up*sin(p))*(1-cos(theta))))


def altitude(height, angle, distance):
    # Intersection of an unrefracted ray with the radial at the next sample.
    a = radians(angle)
    return (EARTH_RADIUS_KM+height)*cos(a)/cos(a+distance/EARTH_RADIUS_KM)-EARTH_RADIUS_KM


def obstruction(p, z):
    # Blend along approximate 3 and 8 km layer boundaries. Optical thickness unknown.
    low = 1-clip((z-2.3)/1.4)
    high = clip((z-7)/2)
    upper = .31*high*(1-clip((z-12)/3))
    mid = .70*(1-low-high)
    broad = .90*p["low"]*low + mid*p["mid"] + upper*p["high"]
    profile = p.get("profile", [])
    for (bottom, below), (top, above) in zip(profile, profile[1:]):
        if bottom <= z <= top:
            cover = below + (above-below)*(z-bottom)/(top-bottom)
            return .5*(broad + cover*(.90*low + mid + upper))
    return broad


def light_path(points, height, angle, start=0):
    # Negative solar elevation puts the ray's closest approach ahead of us.
    a = angle+degrees(DISTANCES[start]/EARTH_RADIUS_KM)
    if a < 0 and (EARTH_RADIUS_KM+height)*cos(radians(a)) <= EARTH_RADIUS_KM:
        return 0.
    blocks = []
    for i in range(start+1,len(points)):
        z = altitude(height,a,DISTANCES[i]-DISTANCES[start])
        if "profile" in points[i] and "profile" in points[start]:
            z += points[start]["ground"] - points[i]["ground"]
        blocks.append(obstruction(points[i],z))
    # Cloud fractions in adjacent cells are correlated, not independent events.
    return 1-.60*max(blocks)-.40*mean(blocks)


def cloud_light(path, height, angle, i):
    # Taper from underside to edge illumination over one horizon dip.
    # The Sun's elevation here differs from that at the observer.
    sun = angle + degrees(DISTANCES[i] / EARTH_RADIUS_KM)
    dip = degrees(atan2(sqrt(height * (2 * EARTH_RADIUS_KM + height)), EARTH_RADIUS_KM))
    return light_path(path, height, angle, i) * (1 - .45 * clip(sun / dip))


def frame(points, angle, aod, wide=True, colour=True):
    centre = points[:6]
    local = points[0]
    haze = .25 if aod is None else clip((aod-.25)/1.25)
    air = (1-.44*haze)*(1-.36*clip(local["rain"]/2))*(1-.12*clip((local["rh"]-85)/15))
    visible = air*(1-.77*local["low"])
    direct = light_path(centre, .05, max(0.,angle))
    # Direct means warm horizon potential. It can persist as diffuse colour.
    clear = .30*direct*visible if colour else .60*direct*visible*(1-.45*max(local["mid"],local["high"]))

    def illumination(path, i):
        p = path[i]
        visibility = visible if i == 0 else visible*.86*(1-.60*p["low"])
        light = cloud_light if colour else light_path

        def layer_light(lower, upper, fallback):
            total = lit = 0.
            for h, cover in p.get("profile", []):
                if h <= 0 or not lower <= h < upper or not cover:
                    continue
                # Maximum overlap within the layer exposes lower bases first.
                weight = max(0., cover - total) if colour else cover
                lit += weight * light(path, h, angle, i)
                total += weight
            return lit/total if total else mean(light(path, h, angle, i) for h in fallback)

        mid_light = layer_light(3, 8, (4., 6.)) if p["mid"] else 0.
        high_light = layer_light(8, float("inf"), (9., 11.)) if p["high"] else 0.
        mid = .93*sqrt(p["mid"])*mid_light*visibility
        high = sqrt(p["high"])*high_light*visibility*(1-.54*p["mid"])
        if not colour:
            return mid, high, 0., max(mid, high)
        low = .65*sqrt(p["low"])*layer_light(0, 3, (1., 2.))*visibility if p["low"] else 0.
        glow = visible * (1 - (1 - low/visible) * (1 - mid/visible) * (1 - high/visible))
        return mid, high, low, glow

    overhead = illumination(centre, 0)
    paths = [centre]
    if wide and len(points) == 16:
        paths.extend([local] + points[start:start+5] for start in (6, 11))
    layers = [tuple(map(max, overhead, illumination(path, 1))) for path in paths]
    views = [clear + (visible-clear)*glow/visible if colour else max(glow, clear)
             for _, _, _, glow in layers]

    def blend(values):
        return values[0] if len(values) == 1 else .5*values[0]+.25*(values[1]+values[2])

    return dict(score=blend(views), views=views, clear=clear, gap=direct,
                glow=blend([v[3] for v in layers]), low_glow=blend([v[2] for v in layers]),
                high_glow=blend([v[1] for v in layers]),
                mid_glow=blend([v[0] for v in layers]))


def forecast(data, target, bearing, lead, version=VERSION):
    colour = version == VERSION
    v04 = score_forecast(data, target, bearing, lead)
    result = score_forecast(data, target, bearing, lead, colour=True) if colour else v04
    result["v04_index"] = v04["index"]
    result["features"]["v04"] = v04["features"]["base"]
    gfs = data["models"].get("gfs_global", [])
    full = result["mode"] == "multi-height"
    result["profile_points"] = sum("profile" in cell for cell in gfs) if full or colour else 0
    # Isolate the impact of ICON from the expanded viewing geometry.
    centre = score_forecast(data, target, bearing, lead, wide=False)
    result["features"]["centre"] = centre["features"]["base"]
    result.update(shift_range=None, shift_sensitive=False)
    if result["wide_models"] == len(data["models"]):
        trials = []
        for start in (1, 6, 11):
            def lane(cells):
                return [cells[0]] + cells[start:start+5]

            models = {k:lane(v) for k,v in data["models"].items()}
            windows = {k:{t:lane(data["windows"][k][t]) for t in ("-15", "10")} for k in models}
            shifted = dict(data, models=models, windows=windows)
            trials.append(score_forecast(shifted, target, bearing, lead, wide=False, colour=colour)["index"])
        lo, hi = min(trials), max(trials)
        result.update(shift_range=[lo, hi], shift_sensitive=hi-lo >= 10 and any(lo < c <= hi for c in (36, 65)))
    result["features"].update(shift_tested=result["shift_range"] is not None,
                              shift_sensitive=result["shift_sensitive"], icon="icon_global" in data["models"])
    original = dict(data, models={k:v for k,v in data["models"].items() if k != "icon_global"})
    for key, profile in (("v02", False), ("v03", True)):
        earlier = score_forecast(original, target, bearing, lead, use_profile=profile, wide=False) if original["models"] else None
        result[key+"_index"] = earlier["index"] if earlier else None
        result["features"][key] = earlier["features"]["base"] if earlier else None
    return result


def score_forecast(data, target, bearing, lead, use_profile=True, wide=True, colour=False):
    models, aod = data["models"], data["aod"]
    old = combine({k:v[:4] for k,v in models.items()},aod,target.date(),lead)
    old_index = old["index"]
    f = old["features"]
    f.update(legacy=f["base"], timing_range=0., high_glow=0., mid_glow=0.,
             missing_window=1., ifs_delta=0., later_change=0.)
    old.update(legacy_index=old_index, phases=[], mode="single-time baseline", look=None, wide_models=0)
    full = all(len(v) in (6, 16) for v in models.values())
    if not full and not colour:
        return old
    lat = data["points"][0][0]
    windows = data.get("windows",{})
    offsets = [t for t in OFFSETS if t==0 or all(str(t) in windows.get(k,{}) for k in models)] if full else [0]
    angles = {t:elevation(lat,bearing,t) for t in offsets}
    results, indices, raw = {}, {}, {}
    for k, points in models.items():
        results[k] = []
        for t in offsets:
            cells = points if t == 0 else windows[k][str(t)]
            if not use_profile:
                cells = [{key: v for key, v in cell.items() if key != "profile"} for cell in cells]
            results[k].append(frame(cells, angles[t], aod, wide, colour))
        vals = [r["score"] for r in results[k]]
        # Reward a brief window, but temper a single isolated maximum.
        raw[k] = .6*mean(vals)+.4*max(vals)
        # Preserve the original blended score for pre-v0.5 snapshots only.
        indices[k] = raw[k] if colour else .65*raw[k]+.35*old["model_indices"][k]/100
    views = [[mean(row["views"][i] for row in seq) for i in range(3)]
             for seq in results.values() if len(seq) == 3 and all(len(row["views"]) == 3 for row in seq)]
    old["wide_models"] = len(views)
    for i, side in ((1, "left"), (2, "right")):
        votes = sum(v[i] >= .42 and v[i] - max(v[0], v[3-i]) >= .10 for v in views)
        if votes >= 2 and votes > len(models)/2:
            old["look"] = side
    weight = 100 if colour else 65
    phases = [dict(minutes=t, elevation=round(angles[t],2),
                   index=round(weight*mean(seq[i]["score"] for seq in results.values())+(100-weight)*f['legacy'],1))
              for i,t in enumerate(offsets)]
    vals = list(indices.values())
    for key in ("glow","high_glow","mid_glow","low_glow","clear","gap"):
        f[key] = mean(x[key] for seq in results.values() for x in seq)
    f.update(base=mean(vals),spread=max(vals)-min(vals),
             ifs_delta=indices.get("ecmwf_ifs",mean(vals))-mean(vals),
             timing_range=(max(x["index"] for x in phases)-min(x["index"] for x in phases))/100,
             later_change=(phases[-1]["index"]-phases[0]["index"])/100,
             missing_window=float(len(phases)!=3))
    score = round(100*f["base"],1)
    verdict = "promising" if score>=65 else "possible" if score>=36 else "muted"
    reasons = []
    if full and abs(mean(raw.values())-f["legacy"]) >= .35:
        verdict = "uncertain - check the sky"
        reasons.append("the horizon and cloud estimates disagree")
    if f["spread"]>=.25:
        reasons.append("models disagree by at least 25 points")
        if max(vals)>=.60:
            verdict = "mixed forecasts - worth checking"
    if len(vals)==1:
        reasons.append("only one weather model available")
    if not full:
        reasons.append("extended cloud path unavailable, checking sunset only")
    elif len(phases)<3:
        reasons.append("partial weather window")
    if f["timing_range"]>=.2:
        reasons.append("potential changes sharply around sunset")
    if f["gap"]<.55:
        reasons.append("cloud may obscure the solar disk")
    if f["low"]>.60:
        reasons.append("extensive low cloud overhead")
    if f["glow"]>.32 and f["glow"]>f["clear"]:
        strengths = [f["low_glow"], f["mid_glow"], f["high_glow"]]
        layer = ("low", "middle", "high")[strengths.index(max(strengths))]
        reasons.append(layer + " clouds could catch light even away from the disk")
    if f["clear"]>f["glow"]:
        reasons.append("warm horizon more likely than illuminated clouds")
    if f["haze"]>.55:
        reasons.append("substantial aerosol load")
    if f["rain"]>.35:
        reasons.append("rain around sunset")
    if aod is None and not data.get("run_utc"):
        reasons.append("haze unmeasured, using a fixed allowance")
    old.update(index=score,verdict=verdict,reasons=reasons,phases=phases,
               model_indices={k:round(v*100,1) for k,v in indices.items()},
               mode="multi-height" if full else "sunset only")
    return old
