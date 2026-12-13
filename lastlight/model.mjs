// Browser implementation of sunset_model/sky.py and twilight.py.
export const modelVersion = 'india-0.5';
const distances = [0, 25, 75, 150, 250, 350];
export const offsets = [-15, 0, 10];
const { sin, cos, tan, asin, acos, atan2, sqrt, min, max, PI } = Math;
const radians = value => value * PI / 180;
const degrees = value => value * 180 / PI;
const clamp = value => min(1, max(0, value));
const mean = values => values.reduce((sum, value) => sum + value, 0) / values.length;
const score = value => Math.round(value * 1000) / 10;
const earth = 6371;

export function sunset(day, lat, lon) {
  const midnight = Date.parse(day + 'T00:00:00Z');
  const year = new Date(midnight).getUTCFullYear();
  const phase = 2 * PI * (midnight - Date.UTC(year, 0, 1)) /
    (Date.UTC(year + 1, 0, 1) - Date.UTC(year, 0, 1));
  const equation = 229.18 * (.000075 + .001868 * cos(phase) - .032077 * sin(phase)
    - .014615 * cos(2 * phase) - .040849 * sin(2 * phase));
  const declination = .006918 - .399912 * cos(phase) + .070257 * sin(phase)
    - .006758 * cos(2 * phase) + .000907 * sin(2 * phase)
    - .002697 * cos(3 * phase) + .00148 * sin(3 * phase);
  const p = radians(lat);
  const angle = acos((cos(radians(90.833)) - sin(p) * sin(declination)) /
    (cos(p) * cos(declination)));
  const bearing = 180 + degrees(atan2(sin(angle), cos(angle) * sin(p) - tan(declination) * cos(p)));
  const minutes = 720 - 4 * lon - equation + 4 * degrees(angle);
  return { time: midnight + Math.round(minutes * 60) * 1000, bearing: Math.round(bearing * 100) / 100 };
}

export function samplePoints(lat, lon, bearing, wide = false) {
  const p = radians(lat);
  const points = [[lat, lon]];
  // Cross-track offsets stay fixed as sunlight travels towards the observer.
  for (const side of wide ? [0, -25, 25] : [0]) {
    for (const km of distances.slice(1)) {
      const b = radians(bearing) + atan2(side, km);
      const d = Math.hypot(km, side) / earth;
      const q = asin(sin(p) * cos(d) + cos(p) * sin(d) * cos(b));
      const shift = atan2(sin(b) * sin(d) * cos(p), cos(d) - sin(p) * sin(q));
      points.push([Number(degrees(q).toFixed(4)), Number((lon + degrees(shift)).toFixed(4))]);
    }
  }
  return points;
}

function localFactors(local, aod) {
  const rain = clamp(local.rain / 2);
  const haze = aod == null ? .25 : clamp((aod - .25) / 1.25);
  const moist = clamp((local.rh - 85) / 15);
  return { rain, haze, visible: (1 - .77 * local.low) * (1 - .36 * rain)
    * (1 - .12 * moist) * (1 - .44 * haze) };
}

function legacyForecast(cells, aod) {
  const local = cells[0];
  const { visible } = localFactors(local, aod);
  const canvas = 1 - (1 - local.high) * (1 - .8 * local.mid);
  const blocking = cells.slice(1, 4).map(p => max(.94 * p.low, .72 * p.mid, .20 * p.high));
  const gap = 1 - .55 * max(...blocking) - .45 * mean(blocking);
  const glow = visible * gap * (.20 + .80 * sqrt(canvas));
  const clear = visible * gap * (.60 - .18 * canvas);
  return { base: max(glow, clear), gap, glow, clear };
}

function elevation(lat, bearing, minutes) {
  const p = radians(lat), b = radians(bearing), a = radians(-.833);
  const east = cos(a) * sin(b), north = cos(a) * cos(b), up = sin(a);
  const theta = radians(minutes * .25);
  return degrees(asin(up * cos(theta) + cos(p) * east * sin(theta)
    + sin(p) * (north * cos(p) + up * sin(p)) * (1 - cos(theta))));
}

function obstruction(cell, height) {
  const low = 1 - clamp((height - 2.3) / 1.4);
  const high = clamp((height - 7) / 2);
  const upper = .31 * high * (1 - clamp((height - 12) / 3));
  const mid = .70 * (1 - low - high);
  const broad = .90 * cell.low * low + mid * cell.mid + upper * cell.high;
  // Blend bracketing pressure levels with broad coverage to retain unresolved thin layers.
  const profile = cell.profile;
  if (!profile || height < profile[0][0]) return broad;
  for (let j = 1; j < profile.length; j++) {
    const [top, above] = profile[j];
    if (height > top) continue;
    const [bottom, below] = profile[j-1];
    const cover = below + (above - below) * (height - bottom) / (top - bottom);
    return .5 * (broad + cover * (.90 * low + mid + upper));
  }
  return broad;
}

function lightPath(cells, height, angle, start = 0) {
  const a = radians(angle) + distances[start] / earth;
  const elevationRadius = (earth + height) * cos(a);
  if (a < 0 && elevationRadius <= earth) return 0;
  const blocks = cells.slice(start + 1).map((cell, index) => {
    const distance = distances[index + start + 1] - distances[start];
    const terrain = cell.profile && cells[start].profile ? cells[start].ground - cell.ground : 0;
    return obstruction(cell, elevationRadius / cos(a + distance / earth) - earth + terrain);
  });
  return 1 - .60 * max(...blocks) - .40 * mean(blocks);
}

// A horizontal cloud base can catch direct light from below until it enters
// Earth's shadow. Above the local horizon, taper to an allowance for lit edges
// over one horizon dip at this height. This is a proxy for unresolved shapes.
function cloudLight(path, height, angle, i) {
  const sun = angle + degrees(distances[i] / earth);
  const dip = degrees(atan2(sqrt(height * (2 * earth + height)), earth));
  return lightPath(path, height, angle, i) * (1 - .45 * clamp(sun / dip));
}

function frame(cells, angle, aod, wide, colour) {
  const centre = cells.slice(0, 6);
  const local = cells[0];
  const { visible } = localFactors(local, aod);
  const gap = lightPath(centre, .05, max(0, angle));
  const clear = colour ? .30 * gap * visible : .60 * gap * visible * (1 - .45 * max(local.mid, local.high));
  function illumination(path, i) {
    const cell = path[i];
    const visibility = i === 0 ? visible : visible * .86 * (1 - .60 * cell.low);
    const light = colour ? cloudLight : lightPath;
    function layerLight(lower, upper, fallback) {
      let total = 0, lit = 0;
      for (const [height, cover] of cell.profile ?? []) {
        if (height <= 0 || height < lower || height >= upper || !cover) continue;
        // Maximum overlap within a layer. Only newly exposed area at the
        // next level adds a visible underside to the lowest cloudy level.
        const weight = colour ? max(0, cover - total) : cover;
        lit += weight * light(path, height, angle, i);
        total += weight;
      }
      return total ? lit / total : mean(fallback.map(h => light(path, h, angle, i)));
    }
    const midLight = cell.mid ? layerLight(3, 8, [4, 6]) : 0;
    const highLight = cell.high ? layerLight(8, Infinity, [9, 11]) : 0;
    const mid = .93 * sqrt(cell.mid) * midLight * visibility;
    const high = sqrt(cell.high) * highLight * visibility * (1 - .54 * cell.mid);
    if (!colour) return { mid, high, low: 0, glow: max(mid, high) };
    const low = cell.low ? .65 * sqrt(cell.low) * layerLight(0, 3, [1, 2]) * visibility : 0;
    // Combine layers with diminishing returns, separately at each location.
    const glow = visible * (1 - (1 - low / visible) * (1 - mid / visible) * (1 - high / visible));
    return { mid, high, low, glow };
  }
  const overhead = illumination(centre, 0);
  const paths = [centre];
  if (wide && cells.length === 16) {
    for (const start of [6, 11]) paths.push([local, ...cells.slice(start, start + 5)]);
  }
  const nearby = paths.map(path => illumination(path, 1));
  const strongest = key => nearby.map(cloud => max(cloud[key], overhead[key]));
  const glow = strongest('glow');
  const views = glow.map(value => colour ? clear + (visible - clear) * value / visible : max(value, clear));
  // Half the weight stays on the solar bearing. Never select the brightest lane alone.
  const blend = values => values.length === 1 ? values[0] : .5 * values[0] + .25 * (values[1] + values[2]);
  return { base: blend(views), views, clear, gap, glow: blend(glow), lowGlow: blend(strongest('low')),
    midGlow: blend(strongest('mid')), highGlow: blend(strongest('high')) };
}

function verdict(index, values) {
  const spread = max(...values) - min(...values);
  if (spread >= .25 && max(...values) >= .60) return 'mixed forecasts - worth checking';
  if (index >= 65) return 'promising';
  return index >= 36 ? 'possible' : 'muted';
}

export function forecast(data, bearing) {
  const result = scoreForecast(data, bearing, { colour: true });
  // Hold the observer and CAMS fixed. Shift all distant weather coherently
  // rather than cherry-picking the clearest cell at each distance.
  result.shift_range = null;
  result.shift_sensitive = false;
  if (result.phases.length === 3 && result.wide_models === Object.keys(data.models).length) {
    const trials = [1, 6, 11].map(start => {
      const lane = cells => [cells[0], ...cells.slice(start, start + 5)];
      const models = {}, windows = {};
      for (const [name, cells] of Object.entries(data.models)) {
        models[name] = lane(cells);
        windows[name] = { '-15': lane(data.windows[name][-15]), 10: lane(data.windows[name][10]) };
      }
      return scoreForecast({ ...data, models, windows }, bearing, { wide: false, colour: true }).index;
    });
    const lo = min(...trials), hi = max(...trials);
    result.shift_range = [lo, hi];
    result.shift_sensitive = hi - lo >= 10 && [36, 65].some(cut => lo < cut && hi >= cut);
  }
  const count = data.models.gfs_global?.filter(cell => cell.profile).length ?? 0;
  const previous = { ...data, models: { ...data.models } };
  delete previous.models.icon_global;
  const comparable = Object.keys(previous.models).length > 0;
  return { ...result, profile_points: count,
    v04_index: scoreForecast(data, bearing).index,
    v03_index: comparable ? scoreForecast(previous, bearing, { wide: false }).index : null,
    v02_index: comparable ? scoreForecast(previous, bearing, { wide: false, useProfile: false }).index : null };
}

function scoreForecast(data, bearing, { useProfile = true, wide = true, colour = false } = {}) {
  const { models, windows = {}, aod, points } = data;
  const names = Object.keys(models);
  if (!names.length || names.some(name => models[name].length < 4)) {
    throw new Error('No complete set of weather inputs');
  }
  const legacy = names.map(name => legacyForecast(models[name], aod));
  const legacyMean = mean(legacy.map(x => x.base));
  const full = names.every(name => [6, 16].includes(models[name].length));
  const times = full ? offsets.filter(t => t === 0 || names.every(name => windows[name]?.[t])) : (colour ? [0] : []);
  const angles = times.map(t => elevation(points[0][0], bearing, t));
  const results = names.map(name => times.map((t, i) => {
    const cells = t === 0 ? models[name] : windows[name][t];
    return frame(useProfile ? cells : cells.map(({ profile, ...cell }) => cell), angles[i], aod, wide, colour);
  }));
  const views = results.filter(rows => rows.length === 3 && rows.every(row => row.views.length === 3))
    .map(rows => [0, 1, 2].map(i => mean(rows.map(row => row.views[i]))));
  const votes = [1, 2].map(i => views.filter(v =>
    v[i] >= .42 && v[i] - max(v[0], v[3-i]) >= .10).length);
  const winner = votes.findIndex(n => n >= 2 && n > names.length / 2);
  const look = winner < 0 ? null : ['left', 'right'][winner];
  const raw = results.map(rows => rows.length
    ? .6 * mean(rows.map(x => x.base)) + .4 * max(...rows.map(x => x.base)) : null);
  const values = raw.map((value, i) => value === null ? legacy[i].base
    : colour ? value : .65 * value + .35 * score(legacy[i].base) / 100);
  const phaseWeight = colour ? 1 : .65;
  const phases = times.map((minutes, i) => ({
    minutes, elevation: Math.round(angles[i] * 100) / 100,
    index: score(phaseWeight * mean(results.map(rows => rows[i].base)) + (1 - phaseWeight) * legacyMean),
  }));
  const index = score(mean(values));
  const local = names.map(name => models[name][0]);
  const frames = times.length ? results.flat() : legacy;
  const average = key => mean(frames.map(x => x[key]));
  const reasons = [];
  const sensitive = full && Math.abs(mean(raw) - legacyMean) >= .35;
  const spread = max(...values) - min(...values);
  let outlook = verdict(index, values);
  if (sensitive) {
    reasons.push('The horizon and cloud estimates disagree. Check the sky.');
    if (outlook !== 'mixed forecasts - worth checking') outlook = 'uncertain - check the sky';
  }
  if (spread >= .25) reasons.push('Weather models differ by at least 25 points.');
  if (values.length === 1) reasons.push('Only one weather model is available.');
  if (!full) reasons.push('The extended cloud path is unavailable. Checking sunset only.');
  else if (phases.length !== 3) reasons.push('Some times around sunset are missing.');
  if (phases.length && max(...phases.map(x => x.index)) - min(...phases.map(x => x.index)) >= 20) {
    reasons.push('Colour potential changes sharply around sunset.');
  }
  if (average('gap') < .55) reasons.push('A cloud bank could hide the solar disk.');
  if (mean(local.map(x => x.low)) > .60) reasons.push('Extensive low cloud is forecast overhead.');
  if (times.length && average('glow') > .32 && average('glow') > average('clear')) {
    const strengths = ['lowGlow', 'midGlow', 'highGlow'].map(average);
    const layer = ['Low', 'Middle', 'High'][strengths.indexOf(max(...strengths))];
    reasons.push(layer + ' clouds could still catch light.');
  }
  if (average('clear') > average('glow')) reasons.push('A warm horizon is more likely than colourful clouds.');
  if (mean(local.map(x => localFactors(x, aod).haze)) > .55) reasons.push('Haze may reduce colour.');
  if (mean(local.map(x => localFactors(x, aod).rain)) > .35) reasons.push('Rain is forecast around sunset.');
  if (aod == null && !data.run_utc) reasons.push('CAMS unavailable. Using a fixed haze allowance.');
  return {
    index, legacy_index: score(legacyMean), verdict: outlook, phases, reasons,
    wide_models: views.length, look,
    model_indices: Object.fromEntries(names.map((name, i) => [name, score(values[i])])),
    mode: full ? 'multi-height' : 'sunset only',
  };
}
