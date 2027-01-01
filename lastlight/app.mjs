import { modelVersion, sunset } from './model.mjs';
import { experimentalScore } from './experimental.mjs';
import { experimentalSky, forecastConfidence, outingAdvice, standardSky } from './outlook.mjs';
import { setupFeedback, retainForecast, personalMessage } from './feedback.mjs';
import { areaName, fetchForecast, indiaDay, readCoordinate, providers, searchLocations } from './weather.mjs';

const byId = id => document.getElementById(id);
const showFeedback = setupFeedback(byId, downloadJSON);
const buttons = [...document.querySelectorAll('.dates button')];
const live = byId('liveMode');
const sample = byId('sampleMode');
const locationForm = byId('locationForm');
const locationPicker = byId('locationPicker');
const locationQuery = byId('locationQuery');
const locateButton = byId('useLocation');
const locationResults = byId('locationResults');
const historyDay = byId('historyDay');
const historyLead = byId('historyLead');
const historyToggle = byId('historyToggle');
function latestPastDay(now, location) {
  const today = indiaDay(now);
  return sunset(today, ...location).time <= now ? today : indiaDay(now - 86400000);
}
const examples = [
  { index: 78, time: 25, title: 'Worth stepping out.', note: 'High clouds could turn peach and pink above a clear western horizon. Stay a few minutes after the sun dips.' },
  { index: 28, time: 25, title: 'A quieter evening.', note: 'A low bank of cloud could hide the sun. Look for a thin strip of amber before it sets.' },
  { index: 54, time: 26, title: 'Keep an eye on the clouds.', note: 'Haze could mute the horizon. Breaks in the cloud may let some colour through.' },
];
const clock = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: 'numeric', minute: '2-digit', hour12: true });
const dayFormat = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', weekday: 'short', day: 'numeric', month: 'short' });
const requestMemo = new Map();
const inFlight = new Map();
// Preserve browser preferences and cached forecasts across the rebrand.
const storagePrefix = 'lastlight-forecast-';
const locationKey = 'lastlight-location';
const favouritesKey = 'saanjh-favourites';
const favouriteToggle = byId('favouriteToggle');
// City links apply to this visit. Only an explicit selection changes the saved location.
const cities = [...document.querySelectorAll('.city-links a')];
const legacyCity = new URLSearchParams(globalThis.location?.search).get('city');
let city = cities.find(link => link.getAttribute('aria-current') === 'page')
  ?? (legacyCity && cities.find(link => link.getAttribute('href') === 'sunset-in-' + legacyCity + '.html'));
const cityPlace = link => ({ name: link.textContent, point: readCoordinate(link.dataset.point) });
let { name: locationName, point } = city ? cityPlace(city)
  : validLocation(readStored(locationKey)) ?? cityPlace(cities.find(link => link.hasAttribute('data-default')));
let mode = 'live', selected = null;
let days, shortcuts, generation = 0, displayedForecast;
let searchGeneration = 0, searchTimer;

function text(id, value) {
  byId(id).textContent = value;
}

function readStored(key) {
  try { return JSON.parse(localStorage.getItem(key)); }
  catch { return null; }
}

function validLocation(saved) {
  try {
    if (typeof saved?.name === 'string' && saved.name.trim() &&
        Array.isArray(saved.point) && saved.point.length === 2 && saved.point.every(Number.isFinite)) {
      return { name: saved.name.trim(), point: readCoordinate(saved.point.join(',')) };
    }
  } catch {
    // Storage can be unavailable or contain an invalid location.
  }
}

function locationLabel(name, coords) {
  return name === 'Custom coordinates' ? coords.join(', ') : name;
}

function readFavourites() {
  const saved = readStored(favouritesKey);
  const places = new Map();
  if (Array.isArray(saved)) {
    for (const item of saved) {
      const place = validLocation(item);
      if (place) places.set(place.point.join(','), place);
    }
  }
  return places;
}

function drawFavourites() {
  favouriteToggle.hidden = mode === 'sample';
  if (favouriteToggle.hidden) return;
  const places = readFavourites();
  const current = point.join(',');
  const saved = places.has(current);
  text('favouriteLabel', saved ? 'Saved' : 'Save');
  favouriteToggle.title = saved ? 'Remove from favourites' : 'Save to favourites';
  favouriteToggle.setAttribute('aria-label', 'Save ' + locationLabel(locationName, point) + ' to favourites');
  favouriteToggle.setAttribute('aria-pressed', saved);
  byId('favourites').hidden = !places.size;
  const list = byId('favouriteList');
  list.replaceChildren();
  for (const [key, place] of places) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = locationLabel(place.name, place.point);
    button.setAttribute('aria-pressed', key === current);
    button.addEventListener('click', () => chooseLocation(place.name, place.point));
    list.append(button);
  }
}

favouriteToggle.addEventListener('click', () => {
  const places = readFavourites();
  const key = point.join(',');
  if (!places.delete(key)) places.set(key, { name: locationName, point });
  try {
    localStorage.setItem(favouritesKey, JSON.stringify([...places.values()]));
  } catch {
    text('locationError', 'Could not update favourites. Check browser storage.');
    return;
  }
  text('locationError', '');
  drawFavourites();
});

function formatTime(time) {
  return clock.format(time).toUpperCase();
}

function dateLabel(day) {
  return dayFormat.format(Date.parse(day + 'T12:00:00Z'));
}

function drawGeometry(time, bearing) {
  const hours = /^(.+?)\s*(AM|PM)$/.exec(formatTime(time));
  text('time', hours[1]);
  text('meridiem', hours[2]);
  const names = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
  const namesLong = ['North','North-northeast','Northeast','East-northeast','East','East-southeast',
    'Southeast','South-southeast','South','South-southwest','Southwest','West-southwest',
    'West','West-northwest','Northwest','North-northwest'];
  const direction = Math.round(bearing / 22.5) % 16;
  text('bearing', Math.round(bearing) + '° ' + names[direction]);
  text('direction', namesLong[direction]);
  byId('pointer').setAttribute('transform', 'rotate(' + bearing + ' 50 50)');
  for (const [id, minutes] of [['early', -30], ['middle', 0], ['late', 30]]) {
    text(id, formatTime(time + minutes * 60_000));
  }
}

function drawScore(index, title, note) {
  text('score', index ?? '—');
  text('title', title);
  text('copy', note);
  document.body.style.setProperty('--value', (index ?? 0) + '%');
  byId('confidence').hidden = true;
}

function drawHeader() {
  const inCity = city && mode !== 'sample';
  text('region', inCity ? city.textContent : 'India');
  const tip = byId('cityTip');
  if (tip) {
    tip.hidden = !inCity;
    byId('introText').hidden = !!inCity;
  }
  live.setAttribute('aria-pressed', mode === 'live');
  sample.setAttribute('aria-pressed', mode === 'sample');
  locationForm.hidden = mode === 'sample';
  locationPicker.hidden = mode === 'sample';
  const archive = mode === 'replay';
  byId('historyFields').hidden = !archive;
  byId('archiveNote').hidden = !archive;
  historyDay.disabled = !archive;
  historyToggle.setAttribute('aria-expanded', archive);
  historyToggle.textContent = archive ? 'Upcoming dates' : 'Past dates';
  text('fetchButton', archive ? 'Replay sunset' : 'Fetch forecast');
  buttons.forEach((button, index) => {
    const date = (mode === 'sample' ? days : shortcuts)[index];
    button.hidden = !date;
    button.setAttribute('aria-pressed', date === days[selected]);
    if (date) button.textContent = dateLabel(date);
  });
  const place = mode === 'sample' ? 'Patiala, Punjab' : locationName;
  text('placeName', locationLabel(place, point));
  drawFavourites();
  text('locationHeading', place === 'Custom coordinates' ? 'Sunset at your coordinates' : 'Sunset in ' + place.split(',')[0]);
  text('dateFoot', dateLabel(days[selected]) + ' · ' + days[selected].slice(0, 4));
}

function drawComparison() {
  const show = Boolean(byId('compareModel').checked) && mode !== 'sample';
  byId('comparison').hidden = !show;
  const result = show && displayedForecast;
  const cells = result?.data?.models?.gfs_global;
  const value = result ? experimentalScore(cells) : null;
  text('standardValue', result ? result.index + '/100' : '—');
  const experimentalLabel = value == null ? '—' : Math.round(value) + '/100';
  text('experimentValue', experimentalLabel);
  const missing = 'Some cloud data is missing. v0.6 needs all 16 forecast points towards sunset.';
  text('experimentNote', !result ? 'Load a forecast to compare both models.' :
    value == null ? missing : 'We’re still testing v0.6 in India. Advice and confidence follow v0.5. Open Forecast details to compare the two views.');
  byId('readingNotes').hidden = byId('weatherData').hidden = !displayedForecast;
  byId('experimentalReading').hidden = !result;
  byId('compareDetails').hidden = show;
  text('experimentalDetailScore', experimentalLabel);
  text('experimentalSky', !result ? '' : value == null ? missing : experimentalSky(cells));
  text('experimentalMethod', value == null ? '' :
    'v0.6 looks at low, middle and high clouds in one weather forecast (GFS) at 16 locations. Patterns that drew more sunset posts in US cities score higher. Rain and haze are left out.');
  return value;
}
byId('compareModel').addEventListener('change', drawComparison);
byId('compareDetails').addEventListener('click', () => {
  byId('compareModel').checked = true;
  drawComparison();
  byId('experimentalReading').focus();
});

function drawSample() {
  displayedForecast = undefined;
  drawComparison();
  const example = examples[selected];
  const time = Date.parse(days[selected] + 'T17:' + example.time + ':00+05:30');
  drawGeometry(time, 244);
  drawScore(example.index, example.title, example.note);
  document.body.dataset.day = selected;
  text('status', 'Sample data');
  text('windowText', 'Sample viewing window');
  text('forecastMessage', 'This is a sample sunset. Choose Forecast to see the weather behind a real prediction.');
  byId('saveForecast').hidden = true;
}

let adviceTimer;
function drawForecast(result, cached = false, stale = false) {
  displayedForecast = result;
  drawComparison();
  const colour = Math.max(0, Math.min(result.index, 100)) / 100;
  document.body.dataset.day = 'forecast';
  document.body.style.setProperty('--sky-saturation', 0.35 + 0.75 * colour);
  document.body.style.setProperty('--sky-brightness', 0.78 + 0.26 * colour);
  // Old cached replays could report an outage even though they never requested CAMS.
  const reasons = result.reasons.filter(r => !['Aerosol data unavailable.',
    'CAMS unavailable. Using a fixed haze allowance.'].includes(r));
  const now = Date.now();
  const summary = outingAdvice(result, now, stale, formatTime);
  drawScore(result.index, summary.title, summary.note);
  const confidence = forecastConfidence(result, now, stale);
  text('standardDetailScore', result.index + '/100');
  text('standardSky', standardSky(result));
  const count = Object.keys(result.model_indices).length;
  const source = count === 1 ? 'one weather forecast' : count + ' weather forecasts';
  text('standardMethod', 'v0.5 uses ' + source + ' to check which clouds sunlight can reach ' +
    (result.phases.length > 1 ? 'around sunset' : 'at sunset') +
    '. It also accounts for rain, humidity and ' + (result.data.aod == null ? 'a fixed estimate of haze.' : 'forecast haze.'));
  text('confidenceReason', confidence ? confidence.level + ' confidence. ' + confidence.reason : '');
  text('forecastWarning', result.warnings.join(' '));
  text('forecastMessage', result.kind === 'replay'
    ? 'This replay shows what the forecast suggested before sunset. The actual sky may have looked different.' : '');
  if (confidence) {
    const label = byId('confidence');
    label.hidden = false;
    label.dataset.level = confidence.level;
    text('confidence', confidence.level + ' confidence');
  }
  text('haze', result.kind === 'replay' ? 'Replay uses a fixed haze allowance.'
    : Number.isFinite(result.data?.aod) ? '' : 'Haze data is unavailable. We used a fixed estimate.');
  text('personal', personalMessage(result));
  const advice = [];
  const past = result.kind === 'replay' || now >= result.time;
  if (result.look) advice.push(past ? 'The forecast favoured clouds to the ' + result.look + ' of sunset.'
    : 'Look about 45° to the ' + result.look + ' of sunset for brighter clouds.');
  if (result.shift_sensitive) advice.push('A small shift in distant clouds could change the outlook.');
  text('skyAdvice', advice.join(' '));
  text('status', result.kind === 'replay' ? 'Replay / ' + result.lead + ' min before'
    : (stale ? 'Last saved · ' : cached ? 'Cached · ' : 'Fetched · ') + formatTime(result.fetchedAt) + ' IST');
  text('windowText', summary.peak ? 'Highest sampled score near ' + formatTime(summary.peak) : 'Solar times shown in IST');
  if (!past && typeof window !== 'undefined') {
    const next = result.time - now > 900_000 ? result.time - 900_000 : result.time;
    adviceTimer = setTimeout(() => drawForecast(result, cached, stale), next - now + 1);
  }
  const modelScores = Object.entries(result.model_indices)
    .map(([name, score]) => providers[name] + ' ' + score + '/100');
  const phaseScores = result.phases.map(p => formatTime(result.time + p.minutes * 60_000) + ' ' + p.index + '/100');
  const provenance = result.run ? ['Forecast cycle ' + result.run.replace('T',' ') + ' UTC', 'Fixed haze allowance'] : [];
  if (Number.isFinite(result.data.aod)) provenance.push('CAMS aerosol optical depth at sunset (550 nm) · ' + result.data.aod.toFixed(3));
  if (confidence) provenance.push(confidence.level + ' confidence. ' + confidence.reason);
  const profiles = result.profile_points
    ? 'GFS cloud profiles at sunset for ' + result.profile_points + ' of ' + result.data.models.gfs_global.length + ' points'
    : 'No GFS profiles used at sunset · Standard cloud layers only';
  const position = result.shift_range
    ? ['Cloud position test (±25 km) ' + result.shift_range.join('–') + '/100']
    : ['Cloud position test unavailable'];
  const previous = result.v03_index == null ? [] : [
    'v0.3 central path ' + result.v03_index + '/100', 'v0.2 with fixed heights ' + result.v02_index + '/100'];
  text('details', [modelVersion, ...provenance, profiles, modelScores.join(' · '), phaseScores.join(' · '),
    'Complete side views from ' + result.wide_models + ' of ' + modelScores.length + ' models',
    ...position, 'v0.4 on the same inputs ' + result.v04_index + '/100', ...previous,
    'v0.1 on the same inputs ' + result.legacy_index + '/100', ...reasons, ...result.warnings].join('\n'));
  byId('saveForecast').hidden = false;
}

function savedForecast(key, { forCleanup = false } = {}) {
  if (requestMemo.has(key)) return requestMemo.get(key);
  try {
    const data = JSON.parse(localStorage.getItem(key));
    if ((data?.version === modelVersion || (forCleanup && data?.kind === 'live')) && Number.isFinite(data.fetchedAt)
      && Number.isFinite(data.index) && Array.isArray(data.phases)) return data;
  } catch {
    // Storage can be unavailable in private browsing.
  }
  return null;
}

function remember(key, result) {
  requestMemo.set(key, result);
  try {
    retainForecast(result);
  } catch {
    // Feedback storage is optional. Still try to cache the forecast.
  }
  try {
    localStorage.setItem(key, JSON.stringify(result));
    for (const oldKey of Object.keys(localStorage)) {
      if (!oldKey.startsWith(storagePrefix) || oldKey === key) continue;
      // Earlier live forecasts are still eligible for the rating form.
      const old = savedForecast(oldKey, { forCleanup: true });
      if (!old || Date.now() - old.fetchedAt > 4 * 86_400_000) localStorage.removeItem(oldKey);
    }
  } catch {
    // Continue with the in-memory cache.
  }
}

async function render({ fetchWeather = true } = {}) {
  clearTimeout(adviceTimer);
  const current = ++generation;
  const now = Date.now();
  shortcuts = [-1, 0, 1, 2].map(offset => indiaDay(now + offset * 86_400_000));
  days = mode === 'sample' ? ['2026-12-11', '2026-12-12', '2026-12-13'] : shortcuts;
  selected ??= latestPastDay(now, point) === shortcuts[1] ? 2 : 1;
  const replay = mode === 'replay';
  const lead = replay ? Number(historyLead.value) : null;
  if (replay) {
    historyDay.max = latestPastDay(now, point);
    if (!historyDay.value || historyDay.value > historyDay.max) historyDay.value = historyDay.max;
    days = [historyDay.value];
    selected = 0;
  }
  drawHeader();
  text('haze', '');
  text('personal', '');
  text('skyAdvice', '');
  const day = days[selected];
  showFeedback(point, locationName, mode === 'sample' ? null : day);
  if (mode === 'sample') {
    drawSample();
    return;
  }
  document.body.dataset.day = 0;
  const solar = sunset(day, ...point);
  drawGeometry(solar.time, solar.bearing);
  const key = storagePrefix + [modelVersion, replay ? 'replay-' + lead + '-' + day : day, ...point].join('/');
  const saved = savedForecast(key);
  const maxAge = !replay && saved?.data?.aod == null ? 15 * 60_000
    : solar.time - now < 60 * 60_000 ? 30 * 60_000 : 3 * 60 * 60_000;
  if (saved && now - saved.fetchedAt < maxAge) {
    drawForecast(saved, true);
    return;
  }
  displayedForecast = undefined;
  drawComparison();
  byId('saveForecast').hidden = true;
  text('windowText', 'Solar times shown in IST');
  text('details', '');
  text('forecastMessage', fetchWeather ? 'Checking cloud cover and light…'
    : replay ? 'Choose Replay sunset to see the forecast for this evening.' : 'Fetch a forecast to see what the sky could look like.');
  if (!fetchWeather) {
    drawScore(null, replay ? 'Ready to replay.' : 'Ready to forecast.',
      replay ? 'Use Replay sunset to see the archived colour score.' : 'Use Fetch forecast to see the colour score.');
    text('status', '');
    return;
  }
  drawScore(null, 'Checking the sky.', replay ? 'Fetching archived cloud layers. Replay uses a fixed haze allowance.'
    : 'Fetching cloud layers and haze for the selected evening.');
  text('status', replay ? 'Loading replay' : 'Loading forecast');
  if (!inFlight.has(key)) {
    const pending = fetchForecast(day, point, { lead }).then(result => {
      remember(key, result);
      return result;
    }).finally(() => inFlight.delete(key));
    inFlight.set(key, pending);
  }
  try {
    const result = await inFlight.get(key);
    if (current === generation) drawForecast(result);
  } catch (error) {
    if (current !== generation) return;
    if (saved && (replay || saved.time > Date.now())) {
      drawForecast(saved, true, true);
      text('forecastWarning', 'Refresh failed. ' + error.message + ' ' + byId('forecastWarning').textContent);
    } else {
      if (replay) {
        drawScore(null, 'Replay unavailable.', 'The archive could not supply this forecast. Try another date or check Forecast details.');
      } else drawScore(null, 'Forecast unavailable.', 'Try again using Fetch forecast. The sunset time and direction are still available.');
      text('status', 'Weather data unavailable');
      text('forecastMessage', error.message);
    }
  }
}

function clearLocationResults() {
  locationResults.replaceChildren();
  locationResults.hidden = true;
  text('searchStatus', '');
}

function cancelLocationSearch() {
  clearTimeout(searchTimer);
  searchGeneration++;
  locateButton.disabled = false;
  clearLocationResults();
}

locateButton.addEventListener('click', async () => {
  cancelLocationSearch();
  const current = searchGeneration;
  if (!navigator.geolocation) {
    text('searchStatus', 'Location is unavailable here. Search by city or PIN code.');
    return;
  }
  locateButton.disabled = true;
  text('searchStatus', 'Finding your location…');
  try {
    const { coords } = await new Promise((resolve, reject) =>
      navigator.geolocation.getCurrentPosition(resolve, reject, { timeout: 12000, maximumAge: 60000 }));
    if (current !== searchGeneration) return;
    // Keep only an approximate forecast point, never the raw device coordinates.
    let next;
    try {
      next = readCoordinate(coords.latitude.toFixed(3) + ',' + coords.longitude.toFixed(3));
    } catch {
      text('searchStatus', 'Saanjh currently covers India. Search for a place in India.');
      return;
    }
    text('searchStatus', 'Finding your area…');
    const name = await areaName(next).catch(() => null);
    if (current !== searchGeneration) return;
    if (!name) {
      text('searchStatus', 'Couldn’t identify your area. Try a city or PIN code.');
      return;
    }
    chooseLocation(name, next);
    text('searchStatus', 'Using ' + name + '.');
  } catch (error) {
    if (current !== searchGeneration) return;
    text('searchStatus', error.code === 1
      ? 'Location access is off. Allow it in your browser or search by city or PIN code.'
      : 'Couldn’t find your location. Try again or search by city or PIN code.');
  } finally {
    if (current === searchGeneration) locateButton.disabled = false;
  }
});

function chooseLocation(name, next) {
  if (city) {
    city.removeAttribute('aria-current');
    city = null;
    const url = new URL(location.href);
    if (url.protocol !== 'file:') url.pathname = new URL('./', url).pathname;
    url.searchParams.delete('city');
    history.replaceState(null, '', url);
    document.title = document.body.dataset.homeTitle || document.title;
    document.querySelector('link[rel="canonical"]').href = 'https://saanjh.aayushbindal.me/';
  }
  if (next.some((value, index) => value !== point[index])) selected = null;
  point = next;
  locationName = name;
  try {
    localStorage.setItem(locationKey, JSON.stringify({ name, point }));
  } catch {
    // Keep the selection for this visit if storage is unavailable.
  }
  locationQuery.value = locationLabel(name, point);
  cancelLocationSearch();
  text('locationError', '');
  render({ fetchWeather: false });
  byId('fetchButton').focus();
}

locationQuery.addEventListener('input', event => {
  cancelLocationSearch();
  const query = locationQuery.value.trim();
  if (event?.isComposing || query.length < 3 || /^-?\d[\d.\s]*,/.test(query)) return;
  if (/^\d+$/.test(query) && query.length !== 6) return;
  searchTimer = setTimeout(() => suggestLocations(query), 250);
});
locationQuery.addEventListener('keydown', event => {
  if (event.key === 'ArrowDown' && !locationResults.hidden) {
    event.preventDefault();
    locationResults.querySelector('button')?.focus();
  }
});
locationPicker.addEventListener('keydown', event => {
  if (event.key === 'Escape' && (!locationResults.hidden || locateButton.disabled)) {
    event.preventDefault();
    cancelLocationSearch();
    locationQuery.focus();
  }
});
byId('locationSearch').addEventListener('submit', async event => {
  event.preventDefault();
  cancelLocationSearch();
  const query = locationQuery.value.trim();
  if (query.length < 2) {
    text('searchStatus', 'Enter at least two characters to search.');
    return;
  }
  if (/^\d+$/.test(query) && query.length !== 6) {
    text('searchStatus', 'Enter a six-digit PIN code.');
    return;
  }
  if (/^-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?$/.test(query)) {
    try {
      chooseLocation('Custom coordinates', readCoordinate(query));
    } catch (error) {
      text('searchStatus', error.message);
    }
    return;
  }
  await suggestLocations(query);
});

async function suggestLocations(query) {
  const current = ++searchGeneration;
  text('searchStatus', 'Searching for locations…');
  let matches;
  try {
    matches = await searchLocations(query);
  } catch {
    if (current === searchGeneration) {
      text('searchStatus', 'Location search is unavailable. Try again or enter coordinates.');
    }
    return;
  }
  if (current !== searchGeneration) return;
  if (!matches.length) {
    text('searchStatus', 'No matching locations in India. Try another name, a PIN code, or coordinates.');
    return;
  }
  for (const { name, point } of matches) {
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = name;
    button.addEventListener('click', () => chooseLocation(name, point));
    item.append(button);
    locationResults.append(item);
  }
  locationResults.hidden = false;
  text('searchStatus', 'Choose a matching location.');
}
historyToggle.addEventListener('click', () => {
  if (mode === 'replay') {
    mode = 'live';
    selected = null;
    render();
    return;
  }
  historyDay.value = indiaDay(Date.now() - 86400000);
  mode = 'replay';
  text('locationError', '');
  render();
});
historyDay.addEventListener('change', () => {
  if (mode !== 'replay' || !historyDay.validity.valid || !historyDay.value) return;
  text('locationError', '');
  render({ fetchWeather: false });
});
locationForm.addEventListener('submit', event => {
  event.preventDefault();
  if (mode === 'replay' && (!historyDay.value || historyDay.value > latestPastDay(Date.now(), point))) {
    text('locationError', 'Choose a sunset that has already passed at this location.');
    return;
  }
  text('locationError', '');
  render();
});
buttons.forEach((button, index) => button.addEventListener('click', () => {
  if (mode === 'sample') {
    selected = index;
  } else if (shortcuts[index] <= latestPastDay(Date.now(), point)) {
    historyDay.value = shortcuts[index];
    mode = 'replay';
  } else {
    selected = index;
    mode = 'live';
  }
  text('locationError', '');
  render();
}));
live.addEventListener('click', () => {
  if (mode !== 'live') selected = null;
  mode = 'live';
  render({ fetchWeather: false });
});
sample.addEventListener('click', () => {
  if (mode !== 'sample') selected = 0;
  cancelLocationSearch();
  mode = 'sample';
  byId('help').open = false;
  render();
  byId('locationHeading').focus();
});
byId('about').addEventListener('click', () => {
  const info = byId('help');
  info.open = true;
  info.querySelector('summary').focus();
});
function downloadJSON(value, filename) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
byId('saveForecast').addEventListener('click', () => {
  if (!displayedForecast) return;
  const value = drawComparison();
  const output = value == null ? displayedForecast : { ...displayedForecast,
    experimental: { version: '0.6-single-adjusted', input: 'gfs_global-sunset-snapshot', index: Math.round(value * 10) / 10 } };
  downloadJSON(output, 'saanjh-' + displayedForecast.day + '.json');
});

if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
  navigator.serviceWorker.register('./sw.js').catch(console.warn);
}
locationQuery.value = locationLabel(locationName, point);
render({ fetchWeather: Boolean(city && navigator.onLine) });
