import { modelVersion, sunset } from './model.mjs';
import { fetchForecast, indiaDay, upcomingDays, readCoordinate, providers, sites } from './weather.mjs';

const byId = id => document.getElementById(id);
const buttons = [...document.querySelectorAll('.dates button')];
const live = byId('liveMode');
const sample = byId('sampleMode');
const locationForm = byId('locationForm');
const city = byId('city');
const custom = byId('customPoint');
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
const labels = {
  promising: 'Worth stepping out.',
  possible: 'Some colour possible.',
  muted: 'A quieter evening.',
  'uncertain - check the sky': 'Keep an eye on the clouds.',
  'mixed forecasts - worth checking': 'Mixed outlook.',
};
const clock = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: 'numeric', minute: '2-digit', hour12: true });
const dayFormat = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', weekday: 'short', day: 'numeric', month: 'short' });
const requestMemo = new Map();
const inFlight = new Map();
const storagePrefix = 'lastlight-forecast-';
let mode = 'live', selected = 0, point = null, locationName = '';
let days, generation = 0, displayedForecast;

function text(id, value) {
  byId(id).textContent = value;
}

function formatTime(time) {
  return clock.format(time).toUpperCase();
}

function dateLabel(day) {
  return dayFormat.format(Date.parse(day + 'T12:00:00Z'));
}

function drawGeometry(time, bearing) {
  byId('pointer').setAttribute('visibility', 'visible');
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
}

function drawHeader() {
  live.setAttribute('aria-pressed', mode === 'live');
  sample.setAttribute('aria-pressed', mode === 'sample');
  locationForm.hidden = mode === 'sample';
  const archive = mode === 'replay';
  byId('historyFields').hidden = !archive;
  byId('archiveNote').hidden = !archive;
  historyDay.disabled = !archive;
  historyToggle.setAttribute('aria-expanded', archive);
  historyToggle.textContent = archive ? 'Upcoming dates' : 'Past dates';
  text('fetchButton', archive ? 'Replay sunset' : 'Fetch forecast');
  buttons.forEach((button, index) => {
    button.setAttribute('aria-pressed', selected === index);
    button.hidden = !days.length || (archive && index > 0);
    button.disabled = archive || !days.length;
    if (!days.length) return;
    button.textContent = dateLabel(archive ? days[0] : days[index]) + (archive ? ' ' + days[0].slice(0,4) : '');
  });
  const place = mode === 'sample' ? 'Patiala, Punjab' : locationName;
  text('placeName', place || 'No location selected');
  text('locationHeading', !place ? 'Find your sunset' : place === 'Custom coordinates' ? 'Sunset at your coordinates' : 'Sunset in ' + place.split(',')[0]);
  text('dateFoot', days.length ? dateLabel(days[selected]) + ' · ' + days[selected].slice(0, 4) : '');
}

function drawSample() {
  displayedForecast = undefined;
  const example = examples[selected];
  const time = Date.parse(days[selected] + 'T17:' + example.time + ':00+05:30');
  drawGeometry(time, 244);
  drawScore(example.index, example.title, example.note);
  document.body.dataset.day = selected;
  text('status', 'Sample data');
  text('windowText', 'Sample viewing window');
  text('details', 'Fixed examples for exploring the design.');
  byId('saveForecast').hidden = true;
}

function drawForecast(result, cached = false, stale = false) {
  displayedForecast = result;
  const rounded = Math.round(result.index * 10) / 10;
  const colour = Math.max(0, Math.min(result.index, 100)) / 100;
  document.body.dataset.day = 'forecast';
  document.body.style.setProperty('--sky-saturation', 0.35 + 0.75 * colour);
  document.body.style.setProperty('--sky-brightness', 0.78 + 0.26 * colour);
  drawScore(rounded, labels[result.verdict], result.reasons.slice(0, 3).join(' ')
    || 'The available weather models show some potential for colour.');
  text('status', (stale ? 'Last saved · ' : cached ? 'Cached · ' : 'Fetched · ') + formatTime(result.fetchedAt) + ' IST');
  if (result.kind === 'replay') {
    text('status', 'Replay / ' + result.lead + ' min before');
  }
  const strongest = result.phases.reduce((best, phase) => phase.index > best.index ? phase : best,
    { index: -1, minutes: 0 });
  text('windowText', strongest.index >= 36 ? 'Highest sampled score near ' +
    formatTime(result.time + strongest.minutes * 60_000) : 'Solar times shown in IST');
  const modelScores = Object.entries(result.model_indices)
    .map(([name, score]) => providers[name] + ' ' + score + '/100');
  const phaseScores = result.phases.map(p => formatTime(result.time + p.minutes * 60_000) + ' ' + p.index + '/100');
  const provenance = result.run ? ['Forecast cycle ' + result.run.replace('T',' ') + ' UTC', 'Fixed haze allowance'] : [];
  text('details', [modelVersion, ...provenance, ...modelScores, ...phaseScores,
    'v0.1 on the same inputs ' + result.legacy_index + '/100', ...result.warnings].join(' · '));
  byId('saveForecast').hidden = false;
}

function savedForecast(key) {
  if (requestMemo.has(key)) return requestMemo.get(key);
  try {
    const data = JSON.parse(localStorage.getItem(key));
    if (data?.version === modelVersion && Number.isFinite(data.fetchedAt)
      && Number.isFinite(data.index) && Array.isArray(data.phases)) return data;
  } catch {
    // Storage can be unavailable in private browsing.
  }
  return null;
}

function remember(key, result) {
  requestMemo.set(key, result);
  try {
    localStorage.setItem(key, JSON.stringify(result));
    for (const oldKey of Object.keys(localStorage)) {
      if (!oldKey.startsWith(storagePrefix) || oldKey === key) continue;
      const old = savedForecast(oldKey);
      if (!old || Date.now() - old.fetchedAt > 4 * 86_400_000) localStorage.removeItem(oldKey);
    }
  } catch {
    // Continue with the in-memory cache.
  }
}

async function render() {
  const current = ++generation;
  const now = Date.now();
  if (mode !== 'sample' && !point) {
    days = [];
    drawHeader();
    displayedForecast = undefined;
    byId('saveForecast').hidden = true;
    document.body.dataset.day = 0;
    drawScore(null, 'Choose a location.', 'Select a city or enter coordinates to get a sunset forecast.');
    for (const id of ['time', 'bearing', 'early', 'middle', 'late']) text(id, '-');
    for (const id of ['meridiem', 'direction', 'details', 'status']) text(id, '');
    byId('pointer').setAttribute('visibility', 'hidden');
    text('windowText', 'Solar times shown in IST');
    return;
  }
  days = mode === 'sample' ? ['2026-12-11', '2026-12-12', '2026-12-13'] : upcomingDays(now, point);
  const replay = mode === 'replay';
  const lead = replay ? Number(historyLead.value) : null;
  if (replay) {
    historyDay.max = latestPastDay(now, point);
    if (!historyDay.value || historyDay.value > historyDay.max) historyDay.value = historyDay.max;
    days = [historyDay.value];
    selected = 0;
  }
  drawHeader();
  if (mode === 'sample') {
    drawSample();
    return;
  }
  document.body.dataset.day = 0;
  const day = days[selected];
  const solar = sunset(day, ...point);
  drawGeometry(solar.time, solar.bearing);
  const key = storagePrefix + [modelVersion, replay ? 'replay-' + lead + '-' + day : day, ...point].join('/');
  const saved = savedForecast(key);
  const maxAge = solar.time - now < 60 * 60_000 ? 30 * 60_000 : 3 * 60 * 60_000;
  if (saved && now - saved.fetchedAt < maxAge) {
    drawForecast(saved, true);
    return;
  }
  displayedForecast = undefined;
  byId('saveForecast').hidden = true;
  drawScore(null, 'Checking the sky.', 'Fetching cloud layers and haze for the selected evening.');
  text('status', replay ? 'Loading replay' : 'Loading forecast');
  text('windowText', 'Solar times shown in IST');
  text('details', '');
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
      text('details', byId('details').textContent + ' · Refresh failed. ' + error.message);
    } else {
      if (replay) {
        drawScore(null, 'Replay unavailable.', 'The archive could not supply this forecast. Try another date or check Forecast details.');
      } else drawScore(null, 'Forecast unavailable.', 'Try again using Fetch forecast. The sunset time and direction are still available.');
      text('status', 'Weather data unavailable');
      text('details', error.message);
    }
  }
}

city.add(new Option('Select a city', '', true, true));
for (const name of Object.keys(sites)) city.add(new Option(name, name));
city.add(new Option('Custom coordinates', 'custom'));
city.addEventListener('change', () => {
  const isCustom = city.value === 'custom';
  custom.hidden = !isCustom;
  custom.required = isCustom;
  if (isCustom) custom.focus();
});
historyToggle.addEventListener('click', () => {
  if (mode === 'replay') {
    mode = 'live';
    selected = 0;
    render();
    return;
  }
  try {
    const location = city.value === 'custom' ? readCoordinate(custom.value) : sites[city.value];
    if (!location) throw new Error('Choose a location first.');
    historyDay.max = latestPastDay(Date.now(), location);
    historyDay.value = indiaDay(Date.now() - 86400000);
    historyDay.disabled = false;
    mode = 'replay';
    locationForm.requestSubmit();
  } catch (error) {
    text('locationError', error.message);
  }
});
city.addEventListener('change', () => {
  if (mode === 'replay') historyDay.max = indiaDay(Date.now());
});
locationForm.addEventListener('submit', event => {
  event.preventDefault();
  try {
    const next = city.value === 'custom' ? readCoordinate(custom.value) : sites[city.value];
    if (!next) throw new Error('Choose a location first.');
    if (mode === 'replay' && (!historyDay.value || historyDay.value > latestPastDay(Date.now(), next))) {
      throw new Error('Choose a sunset that has already passed at this location.');
    }
    if (next !== point) selected = 0;
    point = next;
    locationName = city.value === 'custom' ? 'Custom coordinates' : city.value;
    text('locationError', '');
    render();
  } catch (error) {
    text('locationError', error.message);
  }
});
buttons.forEach((button, index) => button.addEventListener('click', () => {
  selected = index;
  render();
}));
live.addEventListener('click', () => {
  if (mode !== 'live') selected = 0;
  mode = 'live';
  render();
});
sample.addEventListener('click', () => {
  if (mode !== 'sample') selected = 0;
  mode = 'sample';
  render();
});
byId('about').addEventListener('click', () => {
  const info = byId('help');
  info.open = true;
  info.querySelector('summary').focus();
});
byId('saveForecast').addEventListener('click', () => {
  if (!displayedForecast) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(displayedForecast, null, 2)], { type: 'application/json' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'lastlight-' + displayedForecast.day + '.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
  navigator.serviceWorker.register('./sw.js').catch(console.warn);
}
render();
