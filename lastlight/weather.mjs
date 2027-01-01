import { forecast, offsets, samplePoints, sunset, modelVersion } from './model.mjs';

const forecastEndpoint = 'https://api.open-meteo.com/v1/forecast';
const airEndpoint = 'https://air-quality-api.open-meteo.com/v1/air-quality';
const geocodingEndpoint = 'https://photon.komoot.io/api/';
const cloudFields = ['cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high'];
const fields = [...cloudFields, 'relative_humidity_2m', 'precipitation'];
const pressureLevels = [925, 850, 700, 600, 500, 400, 300, 250, 200];
const profileFields = pressureLevels.flatMap(p => ['cloud_cover_' + p + 'hPa', 'geopotential_height_' + p + 'hPa']);
export const providers = { ecmwf_ifs: 'ECMWF IFS', gfs_global: 'NOAA GFS', icon_global: 'DWD ICON' };

function inPilotArea(lat, lon) {
  return lat >= 6 && lat <= 38 && lon >= 67 && lon <= 98;
}

export function readCoordinate(text) {
  const parts = text.trim().split(',').map(x => x.trim());
  if (parts.length !== 2 || parts.some(x => !/^-?\d+(?:\.\d+)?$/.test(x))) {
    throw new Error('Enter coordinates as latitude, longitude.');
  }
  const [lat, lon] = parts.map(Number);
  if (!inPilotArea(lat, lon)) {
    throw new Error('Enter a location in the India pilot area.');
  }
  return [Number(lat.toFixed(4)), Number(lon.toFixed(4))];
}

export function indiaDay(time) {
  return new Date(time + (5 * 60 + 30) * 60_000).toISOString().slice(0, 10);
}

async function getJSON(base, params, fetchData) {
  const url = new URL(base);
  Object.entries(params).forEach(([key, value]) => {
    if (Array.isArray(value)) value.forEach(item => url.searchParams.append(key, item));
    else url.searchParams.set(key, value);
  });
  const response = await fetchData(url.href, { signal: AbortSignal.timeout(12_000), cache: 'no-store' });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    if (response.status === 429) throw new Error('Weather service rate limit reached. Try again later.');
    const error = new Error(body.reason || ('Weather service returned HTTP ' + response.status));
    error.status = response.status;
    throw error;
  }
  return response.json();
}

const placeTypes = ['city', 'town', 'suburb', 'neighbourhood', 'village', 'hamlet'];

export async function areaName([lat, lon], fetchData = fetch) {
  const { features = [] } = await getJSON(new URL('/reverse', geocodingEndpoint), {
    lat, lon, lang: 'en', limit: 3,
  }, fetchData);
  for (const { properties: p } of features) {
    if (p?.countrycode !== 'IN') continue;
    // The closest feature can be a home, shop or street. Only use populated place names.
    const place = p.osm_key === 'place' && placeTypes.includes(p.osm_value) ? p.name : null;
    const area = p.locality || p.district || place || p.city || p.county;
    if (area) return [...new Set([area, p.city || p.county, p.state].filter(Boolean))].join(', ');
  }
  return null;
}

export async function searchLocations(query, fetchData = fetch) {
  const q = query.trim();
  const pin = /^\d+$/.test(q);
  if (pin && q.length !== 6) return [];
  const filters = pin ? { layer: 'other' } : { osm_tag: placeTypes.map(type => 'place:' + type) };
  const { features = [] } = await getJSON(geocodingEndpoint, {
    q, countrycode: 'IN', lang: 'en', limit: 24, ...filters,
  }, fetchData);

  const matches = [];
  for (const feature of features) {
    const { name, countrycode, osm_value: type, city, county, state } = feature.properties ?? {};
    const [lon, lat] = feature.geometry?.coordinates ?? [];
    if (countrycode !== 'IN' || !name || !Number.isFinite(lat) || !Number.isFinite(lon)
        || !inPilotArea(lat, lon)) continue;
    if (pin ? type !== 'postcode' || name !== q : !placeTypes.includes(type)) continue;

    const major = type === 'city' || type === 'town';
    const locality = major ? null : city || county;
    const label = [...new Set([name, locality, state].filter(Boolean))].join(', ');
    // Photon may return several tiny villages called "Pat" ahead of Patna and Patiala.
    const exact = name.toLowerCase() === q.toLowerCase();
    const prefix = name.toLowerCase().startsWith(q.toLowerCase());
    let rank = prefix ? 4 : 5;
    if (exact && major) rank = type === 'city' ? 0 : 1;
    else if (exact && q.length > 3) rank = 2;
    else if (prefix && major) rank = 3;
    matches.push({ name: label, point: readCoordinate(lat + ',' + lon), rank });
  }
  matches.sort((a, b) => a.rank - b.rank);
  const unique = new Map();
  for (const { name, point } of matches) {
    if (!unique.has(name)) unique.set(name, { name, point });
    if (unique.size === 8) break;
  }
  return [...unique.values()];
}

function read(hourly, key, time, upper = 100, accumulated = false) {
  const hour = Math.floor(time / 3600) * 3600;
  const fraction = (time - hour) / 3600;
  function readHour(stamp) {
    const value = hourly[key]?.[hourly.time.indexOf(stamp)];
    if (!Number.isFinite(value) || value < 0 || value > upper) {
      throw new Error('Missing or invalid ' + key);
    }
    return value;
  }
  if (fraction === 0) return readHour(hour);
  if (accumulated) return readHour(hour + 3600);
  // Preserve a constant layer exactly. Roundoff above 100% invalidates the entire GFS snapshot.
  const start = readHour(hour), end = readHour(hour + 3600);
  return start === end ? start : (1 - fraction) * start + fraction * end;
}

function parseCells(payload, points, name, time) {
  if (!Array.isArray(payload) || payload.length !== points.length) throw new Error('Incomplete weather grid');
  return points.map(([lat, lon], i) => {
    const part = payload[i];
    const { latitude, longitude, hourly } = part;
    if (!(Math.max(Math.abs(lat - latitude), Math.abs(lon - longitude)) <= .40)) {
      throw new Error('Weather grid too far from the requested point');
    }
    function at(key, upper, accumulated) {
      return read(hourly, key in hourly ? key : key + '_' + name, time, upper, accumulated);
    }
    const [low, mid, high] = cloudFields.map(key => at(key) / 100);
    const cell = { low, mid, high, rh: at(fields[3]), rain: at(fields[4], 1000, true), grid: [latitude, longitude] };
    if (name === 'gfs_global' && Number.isFinite(part.elevation)) {
      try {
        // Store kilometres above local ground, discarding pressure surfaces below terrain.
        const profile = pressureLevels.map(p => [
          (at('geopotential_height_' + p + 'hPa', 20000) - part.elevation) / 1000,
          at('cloud_cover_' + p + 'hPa') / 100,
        ]).filter(([height]) => height > 0);
        if (profile.length >= 2 && profile.every(([h], j) => !j || h > profile[j-1][0])) {
          cell.profile = profile;
          cell.ground = part.elevation / 1000;
        }
      } catch {
        // A missing pressure level leaves the broad cloud layers usable.
      }
    }
    return cell;
  });
}

const archiveEndpoint = 'https://single-runs-api.open-meteo.com/v1/forecast';

function archiveCycle(time, lead) {
  const cycle = 6 * 3600_000;
  const cutoff = time - (lead + 7 * 60) * 60_000;
  return new Date(Math.floor(cutoff / cycle) * cycle).toISOString().slice(0, 16);
}

async function weatherGrid(params, points, fetchData) {
  if (!params.run) return getJSON(forecastEndpoint, params, fetchData);
  try {
    return await getJSON(archiveEndpoint, params, fetchData);
  } catch (error) {
    if (error.status !== 400) throw error;
    const cells = [];
    for (const [latitude, longitude] of points.slice(0, 6)) {
      const response = await getJSON(archiveEndpoint, { ...params, latitude, longitude }, fetchData);
      cells.push(Array.isArray(response) ? response[0] : response);
    }
    return cells;
  }
}

export async function fetchForecast(day, point, { fetchData = fetch, clock = Date.now, lead = null } = {}) {
  const { time, bearing } = sunset(day, ...point);
  const replay = lead !== null;
  if (replay && ![45, 180, 360].includes(lead)) throw new Error('Choose an available forecast lead.');
  if (replay && time > clock()) throw new Error('Choose a sunset that has already passed.');
  const run = replay ? archiveCycle(time, lead) : null;
  if (run && run < '2024-03-14') throw new Error('Choose a date from 15 March 2024 onward.');
  if (!replay && time <= clock()) throw new Error('This sunset has passed. Select a later day.');
  const points = samplePoints(...point, bearing, true);
  const utcDay = new Date(time).toISOString().slice(0, 10);
  const base = { start_date: utcDay, end_date: utcDay, timeformat: 'unixtime', timezone: 'GMT' };
  const range = replay ? { run, timeformat: 'unixtime' } : base;
  const params = { ...range, latitude: points.map(p => p[0]).join(','), longitude: points.map(p => p[1]).join(','),
    hourly: fields.join(','), cell_selection: 'nearest' };
  const names = run && run < '2026-04-02' ? ['ecmwf_ifs'] : Object.keys(providers);
  const requests = names.map(async name => {
    const query = { ...params, models: name };
    let response;
    if (name === 'gfs_global') {
      try {
        response = await weatherGrid({ ...query, hourly: [...fields, ...profileFields].join(',') }, points, fetchData);
      } catch (error) {
        if (error.status !== 400) throw error;
      }
    }
    response ??= await weatherGrid(query, points, fetchData);
    const phases = {};
    for (const offset of offsets) {
      const stamp = time / 1000 + offset * 60;
      // A missing side must not discard a valid central forecast.
      for (const size of offset === 0 ? [16, 6, 4] : [16, 6]) {
        try {
          phases[offset] = parseCells(response.slice(0, size), points.slice(0, size), name, stamp);
          break;
        } catch (error) {
          if (size === 4) throw error;
        }
      }
    }
    return { name, cells: phases[0], phases };
  });
  const air = replay ? Promise.resolve(null) : getJSON(airEndpoint, { ...base, latitude: point[0], longitude: point[1],
    hourly: 'aerosol_optical_depth', domains: 'cams_global' }, fetchData)
    .then(response => read(response.hourly, 'aerosol_optical_depth', time / 1000, 10));
  const settled = await Promise.allSettled([...requests, air]);
  const airResult = settled.pop();
  const warnings = settled.flatMap((item, i) => item.status === 'rejected'
    ? [providers[names[i]] + ': ' + item.reason.message] : []);
  const models = {}, windows = {};
  for (const item of settled) {
    if (item.status === 'fulfilled') {
      const { name, cells, phases } = item.value;
      if (Object.values(phases).some(row => row.length < 16)) {
        warnings.push(providers[name] + ' has incomplete side views. Using the central path where needed.');
      }
      models[name] = cells;
      windows[name] = phases;
    }
  }
  if (!Object.keys(models).length) throw new Error(warnings.join(' · '));
  if (airResult.status === 'rejected') warnings.push('CAMS: ' + airResult.reason.message);
  const data = { models, windows, points, run_utc: run, aod: airResult.status === 'fulfilled' ? airResult.value : null };
  const fetchedAt = clock();
  if (!replay && fetchedAt >= time) throw new Error('Sunset passed during the weather request. Select a later day.');
  return { version: modelVersion, kind: replay ? 'replay' : 'live', run, lead, day, point, time, bearing, fetchedAt, warnings, data,
    ...forecast(data, bearing) };
}
