import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { cityPages } from './tools/city_pages.mjs';
import { spawnSync } from 'node:child_process';
import { forecast, samplePoints, sunset } from './lastlight/model.mjs';
import { experimentalScore } from './lastlight/experimental.mjs';
import { fetchForecast, readCoordinate, searchLocations } from './lastlight/weather.mjs';
import { personalOutlook, retainForecast } from './lastlight/feedback.mjs';
import { experimentalSky, forecastConfidence, outingAdvice, standardSky } from './lastlight/outlook.mjs';

const fixtures = spawnSync('python', ['-B', '-c', `
import json, random
from datetime import date
from sky import SITES,sunset,sample_points
from twilight import forecast
random.seed(201)
def sample():
    return dict(low=random.random(),mid=random.random(),high=random.random(),
                rh=random.uniform(50,100),rain=random.random()*3)
rows=[]
for point in SITES.values():
  for month in (3,6,9,12):
    day=date(2026,month,21)
    t,b=sunset(day,*point)
    points=sample_points(*point,b)
    for j in range(10):
      n=4 if j==0 else 16 if j>=7 else 6
      points=sample_points(*point,b,wide=n==16)
      models={k:[sample() for _ in range(n)] for k in ["ecmwf_ifs","gfs_global","icon_global"][:1 if j==1 else 3 if j>=8 else 2]}
      windows={k:{str(o):[sample() for _ in range(max(n,6))] for o in [-15,10][:1 if j==2 else 2]} for k in models}
      if j >= 5:
        for cells in [models["gfs_global"], *windows["gfs_global"].values()]:
          for cell in cells[:j]:
            cell.update(ground=random.random(), profile=[[h,random.random()] for h in (.7,1.4,3.1,5.5,7,9,11)])
      data=dict(models=models,windows=windows,aod=None if j==3 else random.uniform(0,2),points=points)
      result=forecast(data,t,b,180)
      rows.append(dict(day=day.isoformat(),time=round(t.timestamp()*1000),bearing=b,data=data,
        result={k:result[k] for k in ("index","verdict","legacy_index","model_indices","phases","mode","v02_index","v03_index","v04_index","profile_points","wide_models","look","shift_range","shift_sensitive")}))
print(json.dumps(rows))
`], { cwd: 'sunset_model', encoding: 'utf8', maxBuffer: 1024 * 1024 * 30 });
assert.equal(fixtures.status, 0, fixtures.stderr);
const rows = JSON.parse(fixtures.stdout);
for (const { day, time, bearing, data, result } of rows) {
  assert.deepEqual(sunset(day, ...data.points[0]), { time, bearing });
  assert.deepEqual(samplePoints(...data.points[0], bearing, data.points.length === 16), data.points);
  const browser = forecast(data, bearing);
  for (const key of Object.keys(result)) assert.deepEqual(browser[key], result[key], key);
}
console.log(rows.length + ' browser/Python parity cases passed');

const point = [30.340, 76.387];
assert.deepEqual(readCoordinate('30.340, 76.387'), point);
assert.throws(() => readCoordinate('39, 77'));

const now = Date.parse('2026-12-11T13:20:00+05:30');
const fixedClock = () => now;
function providerResponse(url, { broken, limited, heights = true, high } = {}) {
  const { hostname, searchParams: p } = new URL(url);
  const day = p.get('start_date');
  const times = Array.from({ length: 24 }, (_, i) => Date.parse(day + 'T00:00:00Z') / 1000 + i * 3600);
  if (hostname.startsWith('air-quality')) {
    return broken ? new Response('', { status: 503 }) : Response.json({
      hourly: { time: times, aerosol_optical_depth: times.map(() => .3) },
    });
  }
  if (broken && p.get('models') === 'ecmwf_ifs') return new Response('', { status: 503 });
  if (limited) return new Response('', { status: 429 });
  const latitude = p.get('latitude').split(',').map(Number);
  const longitude = p.get('longitude').split(',').map(Number);
  const profile = {};
  if (heights && p.get('hourly').includes('geopotential_height_500hPa')) {
    assert.equal(p.get('models'), 'gfs_global');
    for (const [level, metres] of [[925,800],[850,1500],[700,3050],[600,4300],[500,5600],[400,7300],[300,9400],[250,10500],[200,12000]]) {
      profile['geopotential_height_' + level + 'hPa'] = times.map(() => metres);
      profile['cloud_cover_' + level + 'hPa'] = times.map(() => level === 300 ? 80 : 0);
    }
  }
  return Response.json(latitude.map((lat, i) => ({
    latitude: lat, longitude: longitude[i], elevation: 200,
    hourly: {
      ...profile,
      time: times, cloud_cover_low: times.map(() => 3), cloud_cover_mid: times.map(() => 12),
      cloud_cover_high: times.map(() => high ?? (i === 0 ? 80 : 10)),
      relative_humidity_2m: times.map(() => 60), precipitation: times.map(() => 0),
    },
  })));
}

const full = await fetchForecast('2026-12-11', point, { fetchData: providerResponse, clock: fixedClock });
const gfs = full.data.models.gfs_global;
// Sunset 278 seconds into the hour used to turn 100% into 100.00000000000001%.
const overcast = await fetchForecast('2027-01-02', point, {
  fetchData: url => providerResponse(url, { high: 100 }), clock: fixedClock,
});
assert.equal(overcast.time / 1000 % 3600, 278);
assert.ok(overcast.data.models.gfs_global.every(cell => cell.high === 1));
assert.ok(Number.isFinite(experimentalScore(overcast.data.models.gfs_global)));
await assert.rejects(fetchForecast('2027-01-02', point, {
  fetchData: url => providerResponse(url, { high: 101 }), clock: fixedClock,
}), /cloud_cover_high/);
assert.ok(Number.isFinite(experimentalScore(gfs)));
assert.equal(experimentalScore(gfs.slice(0, 6)), null);
assert.equal(experimentalScore(undefined), null);
assert.equal(experimentalScore([{ ...gfs[0], low: NaN }, ...gfs.slice(1)]), null);
assert.equal(full.phases.length, 3);
assert.equal(full.profile_points, 16);
assert.equal(full.wide_models, 3);
assert.equal(full.look, null);
assert.equal(full.data.points.length, 16);
assert.deepEqual(full.data.models.gfs_global[0].profile[6], [9.2, .8]);
const fixedHeights = await fetchForecast('2026-12-11', point, {
  fetchData: url => providerResponse(url, { heights: false }), clock: fixedClock,
});
assert.equal(fixedHeights.profile_points, 0);
assert.equal(full.version, 'india-0.5');
const advice = (changes, stale = false, at = full.time - 3600000) =>
  outingAdvice({ ...full, ...changes }, at, stale, ms => String((ms - full.time) / 60000));
const bright = { index: 82, verdict: 'promising', reasons: ['High clouds could still catch light.'],
  model_indices: { a: 84, b: 80 }, shift_sensitive: false,
  phases: [{ minutes: -15, index: 62 }, { minutes: 0, index: 72 }, { minutes: 10, index: 88 }] };
const confidenceFor = (hours, changes = {}, stale = false) => forecastConfidence({
  ...bright, kind: 'live', time: full.time, fetchedAt: full.time - hours * 3600_000, ...changes,
}, full.time - 45 * 60_000, stale);
assert.equal(confidenceFor(.75).level, 'Higher');
assert.equal(confidenceFor(20).level, 'Moderate');
assert.equal(confidenceFor(48).level, 'Low'); // Still low when viewing it 45 minutes before sunset.
assert.equal(confidenceFor(.75, { model_indices: { a: 96, b: 61 } }).level, 'Low');
assert.equal(confidenceFor(.75, { phases: bright.phases.slice(0, 1) }).level, 'Low');
assert.equal(confidenceFor(.75, { shift_sensitive: true }).level, 'Moderate');
assert.equal(confidenceFor(.75, {}, true).level, 'Low');
assert.equal(confidenceFor(.75, { kind: 'replay' }), null);
assert.equal(advice(bright).title, 'Worth stepping outside.');
assert.match(advice(bright).note, /High clouds.*after sunset/);
assert.equal(advice({ ...bright, index: 52, verdict: 'possible' }).title, 'Worth a quick look.');
for (const changes of [{ model_indices: { a: 82 } }, { shift_sensitive: true },
  { reasons: ['Rain is forecast around sunset.'] }, { phases: [bright.phases[1]] },
  { model_indices: { a: 98, b: 66 } }, { verdict: 'uncertain - check the sky' }]) {
  assert.equal(advice({ ...bright, ...changes }).title, 'Check the sky first.');
}
assert.match(advice(bright, true).note, /older forecast/);
assert.doesNotMatch(advice({ ...bright, kind: 'replay' }).title, /stepping outside/);
assert.doesNotMatch(advice(bright, false, full.time).title, /stepping outside/);
assert.equal(advice({ ...bright, phases: [{ minutes: -15, index: 90 }, { minutes: 0, index: 47 },
  { minutes: 10, index: 39 }] }, false, full.time - 1000).title, 'Worth a quick look.');
assert.equal(full.v02_index, fixedHeights.v04_index);
assert.notEqual(full.index, full.v04_index);
assert.notEqual(full.index, full.v02_index);
assert.equal(Object.keys(full.model_indices).length, 3);
assert.ok(full.index >= 65);
assert.ok(Math.abs(full.data.aod - .3) < 1e-10);
assert.ok(forecast({ ...full.data, aod: 1.8 }, full.bearing).index < full.index);
const clear = { low: 0, mid: 0, high: 0, rh: 55, rain: 0 };
assert.match(standardSky(bright), /High clouds.*bright/);
assert.match(standardSky({ ...bright, reasons: [...bright.reasons, 'A cloud bank could hide the solar disk.'] }), /hide the sun.*still glow/);
assert.match(standardSky({ reasons: ['Rain is forecast around sunset.'] }), /Rain/);
assert.match(experimentalSky(Array(16).fill(clear)), /gold fading into blue/);
assert.match(experimentalSky(gfs), /higher clouds.*gold or pink/);
assert.match(experimentalSky(gfs.map(c => ({ ...c, low: .9 }))), /low cloud/);
assert.match(experimentalSky([gfs[0], ...gfs.slice(1).map(c => ({ ...c, low: .8 }))]), /cut off/);
function scene(...bright) {
  const models = {}, windows = {};
  bright.forEach((index, i) => {
    const name = ['ecmwf_ifs', 'gfs_global', 'icon_global'][i];
    const cells = full.data.points.map((_, j) => j === index ? { ...clear, high: 1 } : clear);
    models[name] = cells;
    windows[name] = { '-15': cells, '10': cells };
  });
  return forecast({ ...full.data, aod: .1, models, windows }, full.bearing);
}
const left = scene(6, 6), right = scene(11, 11);
assert.equal(left.look, 'left');
assert.equal(right.look, 'right');
assert.equal(left.index, right.index);
const empty = scene(-1, -1);
assert.equal(empty.index, 30);
assert.equal(empty.v04_index, 60);
assert.equal(empty.verdict, 'muted');
assert.equal(advice(empty).title, 'Skip the special trip.');
assert.equal(advice(empty).peak, null);
assert.equal(empty.phases.every(p => p.index === 30), true);
assert.ok(left.v04_index > left.v03_index);
assert.ok(left.index > empty.index && left.index < left.shift_range[1]);
assert.ok(scene(0, 0).index > left.index);
assert.ok(scene(0, 0).reasons.some(reason => reason.includes('High clouds')));
assert.equal(left.shift_sensitive, true);
assert.equal(scene(6).look, null);
assert.equal(scene(6, 11).look, null);
assert.equal(scene(6, 11, 11).look, 'right');
assert.equal(empty.shift_sensitive, false);
const central = await fetchForecast('2026-12-11', point, {
  clock: fixedClock, fetchData: async url => {
    const response = providerResponse(url);
    const body = await response.json();
    if (Array.isArray(body)) body[11].hourly.cloud_cover_mid = [];
    return Response.json(body);
  },
});
assert.equal(central.wide_models, 0);
assert.equal(central.shift_range, null);
assert.equal(central.look, null);
assert.equal(central.profile_points, 6);
assert.equal(central.phases.length, 3);
assert.equal(central.warnings.length, 3);
const iconOnly = await fetchForecast('2026-12-11', point, {
  clock: fixedClock, fetchData: url => {
    const name = new URL(url).searchParams.get('models');
    return name && name !== 'icon_global' ? new Response('', { status: 503 }) : providerResponse(url);
  },
});
assert.equal(iconOnly.v03_index, null);
assert.ok(Number.isFinite(iconOnly.v04_index));
assert.equal(iconOnly.look, null);
assert.ok(Number.isFinite(iconOnly.index));
const partial = await fetchForecast('2026-12-11', point, {
  fetchData: url => providerResponse(url, { broken: true }), clock: fixedClock,
});
assert.equal(Object.keys(partial.model_indices).length, 2);
assert.equal(partial.data.aod, null);
assert.equal(partial.warnings.length, 2);
assert.match(partial.reasons.join(' '), /CAMS unavailable/);
await assert.rejects(fetchForecast('2026-12-11', point, {
  fetchData: url => providerResponse(url, { limited: true }), clock: fixedClock,
}), /rate limit/);
console.log('Full, partial and rejected provider responses passed');

const html = readFileSync('lastlight/index.html', 'utf8');
const sitemap = readFileSync('lastlight/sitemap.xml', 'utf8');
const worker = readFileSync('lastlight/sw.js', 'utf8');
JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
const pages = new Map(cityPages(html));
assert.deepEqual([...pages.keys()], ['sunset-in-delhi.html', 'sunset-in-mumbai.html', 'sunset-in-bengaluru.html']);
const header = source => source.match(/<header>[\s\S]*?<\/header>/)[0];
assert.doesNotMatch(html + sitemap + worker, /sunset-in-patiala|city\.css|city\.mjs/);
for (const [file, page] of pages) {
  const url = 'https://saanjh.aayushbindal.me/' + file;
  assert.ok(sitemap.includes('<loc>' + url + '</loc>'));
  assert.ok(page.includes('rel="canonical" href="' + url + '"'));
  assert.ok(page.includes('property="og:url" content="' + url + '"'));
  assert.equal(header(page), header(html));
  assert.ok(page.includes('aria-current="page" href="' + file + '"'));
  assert.ok(page.includes('id="locationForm"') && page.includes('src="./app.mjs"'));
  assert.ok(page.includes('data-point="28.614,77.209" data-default>New Delhi</a>'));
  assert.ok(html.includes(file) && worker.includes('./' + file));
}
assert.doesNotMatch(html.split('</header>')[0], /id="sampleMode"/);
const element = () => ({
  textContent: '', listeners: {}, value: '', hidden: false, children: [], dataset: {},
  setAttribute() {}, focus() {}, reportValidity() { this.validationShown = true; },
  append(child) { this.children.push(child); },
  replaceChildren() { this.children = []; },
  addEventListener(type, handler) { this.listeners[type] = handler; },
});
const elements = Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m => [m[1], element()]));
const ratings = { 0: element(), value: '' };
elements.feedbackForm.elements = { namedItem: name => name === 'stars' ? ratings : null };
elements.feedbackForm.querySelector = () => null;
elements.feedbackForm.reset = () => {
  ratings.value = '';
  elements.skyPhoto.files = [];
};
const buttons = Array.from({ length: 4 }, element);
const cityLinks = [...html.matchAll(/<a href="(sunset-in-[^"]+)" data-point="([^"]+)"[^>]*>([^<]+)<\/a>/g)]
  .map(([link, file, point, name]) => ({ textContent: name, dataset: { point },
    getAttribute: key => key === 'href' ? file : null, hasAttribute: key => link.includes(key) }));
const document = {
  getElementById: id => elements[id], querySelectorAll: selector => selector === '.city-links a' ? cityLinks : buttons, createElement: element,
  body: { dataset: {}, style: { setProperty() {} } },
};
let calls = 0, rateLimited = false;
let clock = now;
let resolveSlowSearch;
const locationQueries = [];
const cityResult = {
  properties: { name: 'Mysuru', state: 'Karnataka', osm_value: 'city', countrycode: 'IN' },
  geometry: { coordinates: [76.63925, 12.29791] },
};
const placeFeature = props => ({ ...cityResult, properties: { ...cityResult.properties, ...props } });
const prefixMatches = await searchLocations('Pat', async url => {
  assert.ok(new URL(url).searchParams.getAll('osm_tag').includes('place:suburb'));
  return Response.json({ features: [
    placeFeature({ name: 'Pat', osm_value: 'village', county: 'Abdasa', state: 'Gujarat' }),
    placeFeature({ name: 'Patiala', state: 'Punjab' }),
    placeFeature({ name: 'Patiala', state: 'Punjab' }),
    placeFeature({ name: 'Patiala', countrycode: 'NP' }),
    placeFeature({ name: 'Patiala', osm_value: 'station' }),
    placeFeature({ name: 'Pat', osm_value: 'village', county: 'Shahpur', state: 'Madhya Pradesh' }),
  ] });
});
assert.deepEqual(prefixMatches.map(m => m.name), ['Patiala, Punjab', 'Pat, Abdasa, Gujarat', 'Pat, Shahpur, Madhya Pradesh']);
assert.deepEqual(prefixMatches[0].point, [12.2979, 76.6393]);
assert.deepEqual(await searchLocations('570001', async () => Response.json({ features: [
  placeFeature({ name: '570002', osm_value: 'postcode' }),
  placeFeature({ name: '570001', osm_value: 'postcode', county: 'Mysuru taluk' }),
] })), [{ name: '570001, Mysuru taluk, Karnataka', point: [12.2979, 76.6393] }]);
function geocodingResponse(query) {
  if (query === 'Slow city') return new Promise(resolve => { resolveSlowSearch = resolve; });
  if (query === 'Jaipur') return new Response('', { status: 503 });
  if (query === 'Mumbai') return Response.json({});
  if (query === 'Patiala') return Response.json({ features: [
    { ...placeFeature({ name: 'Patiala', state: 'Punjab' }), geometry: { coordinates: [...point].reverse() } },
  ] });
  assert.equal(query, 'Mys');
  return Response.json({ features: [cityResult] });
}
Object.assign(globalThis, { document, localStorage: {
  getItem(key) { return this[key] ?? null; }, setItem(key, value) { this[key] = value; },
  removeItem(key) { delete this[key]; },
}, fetch(url) {
  const { hostname, searchParams } = new URL(url);
  if (hostname === 'photon.komoot.io') {
    assert.equal(searchParams.get('countrycode'), 'IN');
    const query = searchParams.get('q');
    locationQueries.push(query);
    return Promise.resolve(geocodingResponse(query));
  }
  calls++;
  return Promise.resolve(providerResponse(url, { limited: rateLimited }));
} });
Date.now = () => clock;
const flush = () => new Promise(resolve => setImmediate(resolve));
const submit = { preventDefault() {} };
function search(query) {
  elements.locationQuery.value = query;
  elements.locationQuery.listeners.input();
  return elements.locationSearch.listeners.submit(submit);
}
await import('./lastlight/app.mjs');
await flush();
const olderSunset = sunset('2026-12-08', ...point).time;
localStorage.setItem('lastlight-forecast-india-0.4/2026-12-08/30.34/76.387', JSON.stringify({
  ...full, version: 'india-0.4', day: '2026-12-08', time: olderSunset,
  index: full.v04_index, fetchedAt: olderSunset - 180 * 60000,
}));
assert.equal(calls, 0);
assert.equal(elements.locationHeading.textContent, 'Sunset in New Delhi');
assert.match(elements.time.textContent, /^\d/);
assert.equal(elements.feedback.hidden, true);
assert.equal(elements.rateReminder.hidden, true);
assert.deepEqual(buttons.map(button => button.textContent),
  ['Thu 10 Dec', 'Fri 11 Dec', 'Sat 12 Dec', 'Sun 13 Dec']);
elements.locationForm.listeners.submit(submit);
await flush();
assert.equal(calls, 4);
assert.equal(elements.comparison.hidden, true);
const mainScore = elements.score.textContent;
assert.equal(elements.readingNotes.hidden, false);
assert.equal(elements.experimentalReading.hidden, true);
assert.equal(elements.compareDetails.hidden, false);
assert.equal(elements.standardDetailScore.textContent, mainScore + '/100');
assert.match(elements.standardMethod.textContent, /3 weather forecasts.*sunlight/);
assert.match(elements.standardSky.textContent, /High clouds/);
elements.compareDetails.listeners.click();
assert.equal(elements.compareModel.checked, true);
assert.equal(elements.experimentalReading.hidden, false);
assert.equal(elements.experimentalDetailScore.textContent, elements.experimentValue.textContent);
assert.match(elements.experimentalSky.textContent, /higher clouds/);
assert.match(elements.experimentalMethod.textContent, /16 locations/);
elements.compareModel.checked = false;
elements.compareModel.listeners.change();
assert.equal(elements.experimentalReading.hidden, true);
elements.compareModel.checked = true;
elements.compareModel.listeners.change();
assert.equal(elements.comparison.hidden, false);
assert.match(elements.experimentValue.textContent, /^\d+\/100$/);
assert.equal(elements.score.textContent, mainScore);
assert.equal(calls, 4);

elements.locationQuery.value = 'My';
elements.locationQuery.listeners.input();
await new Promise(resolve => setTimeout(resolve, 300));
assert.deepEqual(locationQueries, []);
elements.locationQuery.value = 'Mys';
elements.locationQuery.listeners.input();
await new Promise(resolve => setTimeout(resolve, 300));
assert.deepEqual(locationQueries, ['Mys']);
assert.equal(elements.locationResults.children[0].children[0].textContent, 'Mysuru, Karnataka');
assert.equal(elements.locationHeading.textContent, 'Sunset in New Delhi');

const staleSearch = search('Slow city');
await search('Mys');
assert.equal(elements.locationResults.hidden, false);
assert.equal(elements.locationResults.children.length, 1);
const [result] = elements.locationResults.children[0].children;
assert.equal(result.textContent, 'Mysuru, Karnataka');
result.listeners.click();
assert.equal(elements.locationHeading.textContent, 'Sunset in Mysuru');
assert.equal(elements.locationResults.hidden, true);
const toggleFavourite = () => elements.favouriteToggle.listeners.click();
assert.equal(elements.favourites.hidden, true);
const storeItem = localStorage.setItem;
localStorage.setItem = () => { throw new Error('Storage disabled'); };
toggleFavourite();
assert.match(elements.locationError.textContent, /storage/);
assert.equal(elements.favouriteLabel.textContent, 'Save');
localStorage.setItem = storeItem;
toggleFavourite();
assert.equal(elements.favouriteLabel.textContent, 'Saved');
elements.locationQuery.value = 'Unsubmitted search';
await import('./lastlight/app.mjs?reload=city');
assert.equal(elements.locationHeading.textContent, 'Sunset in Mysuru');
assert.equal(elements.locationQuery.value, 'Mysuru, Karnataka');
await search('30.340, 76.387');
assert.equal(elements.favouriteLabel.textContent, 'Save');
toggleFavourite();
const savedPlaces = JSON.parse(localStorage.getItem('saanjh-favourites'));
assert.equal(savedPlaces.length, 2);
localStorage.setItem('saanjh-favourites', JSON.stringify([...savedPlaces, null, savedPlaces[0], { name: 'Bad', point: [0, 0] }]));
await import('./lastlight/app.mjs?reload=coordinates');
assert.equal(elements.locationHeading.textContent, 'Sunset at your coordinates');
assert.equal(elements.locationQuery.value, '30.34, 76.387');
assert.equal(elements.favourites.hidden, false);
assert.deepEqual(elements.favouriteList.children.map(b => b.textContent), ['Mysuru, Karnataka', '30.34, 76.387']);
const queryCount = locationQueries.length;
elements.favouriteList.children[0].listeners.click();
assert.equal(elements.locationHeading.textContent, 'Sunset in Mysuru');
toggleFavourite();
assert.equal(elements.favouriteLabel.textContent, 'Save');
elements.favouriteList.children[0].listeners.click();
assert.equal(elements.locationQuery.value, '30.34, 76.387');
assert.equal(elements.favouriteLabel.textContent, 'Saved');
toggleFavourite();
assert.equal(elements.favourites.hidden, true);
assert.deepEqual(JSON.parse(localStorage.getItem('saanjh-favourites')), []);
assert.equal(locationQueries.length, queryCount);
resolveSlowSearch(Response.json({ features: [cityResult] }));
await staleSearch;
assert.equal(elements.locationResults.hidden, true);
assert.equal(calls, 4);

await search('Patiala');
assert.equal(locationQueries.at(-1), 'Patiala');
assert.equal(elements.locationResults.hidden, false);
assert.equal(elements.locationResults.children[0].children[0].textContent, 'Patiala, Punjab');
elements.locationResults.children[0].children[0].listeners.click();
assert.equal(elements.locationHeading.textContent, 'Sunset in Patiala');
elements.locationForm.listeners.submit(submit);
await flush();
assert.equal(elements.score.textContent, full.index);
assert.equal(elements.experimentValue.textContent, Math.round(experimentalScore(gfs)) + '/100');
assert.match(elements.details.textContent, /CAMS.*0\.300/);
assert.match(elements.details.textContent, /GFS cloud profiles at sunset for 16 of 16/);
assert.match(elements.details.textContent, /DWD ICON/);
assert.match(elements.details.textContent, /Cloud position test/);
assert.match(elements.details.textContent, /india-0\.5/);
assert.ok(elements.details.textContent.includes('v0.4 on the same inputs ' + full.v04_index));
assert.equal(calls, 8);
elements.locationForm.listeners.submit(submit);
await flush();
assert.equal(calls, 8);
const savedPatiala = localStorage.getItem('lastlight-location');
elements.help.open = true;
elements.sampleMode.listeners.click();
assert.equal(elements.comparison.hidden, true);
assert.equal(elements.readingNotes.hidden, true);
assert.equal(elements.weatherData.hidden, true);
assert.equal(elements.experimentValue.textContent, '—');
assert.equal(elements.favouriteToggle.hidden, true);
assert.equal(elements.help.open, false);
assert.equal(elements.locationPicker.hidden, true);
assert.equal(elements.score.textContent, 78);
assert.equal(elements.status.textContent, 'Sample data');
assert.equal(elements.confidence.hidden, true);
assert.equal(elements.feedback.hidden, true);
assert.equal(elements.haze.textContent, '');
assert.equal(localStorage.getItem('lastlight-location'), savedPatiala);
buttons[1].listeners.click();
assert.equal(elements.score.textContent, 28);
assert.equal(calls, 8);
elements.liveMode.listeners.click();
await flush();
assert.equal(elements.locationPicker.hidden, false);
assert.match(elements.status.textContent, /^Cached/);
clock += 3 * 3600_000 + 1;
rateLimited = true;
elements.locationForm.listeners.submit(submit);
await flush();
assert.match(elements.status.textContent, /^Last saved/);
assert.equal(elements.confidence.hidden, false);
assert.equal(elements.confidence.textContent, 'Low confidence');
await search('Jaipur');
assert.equal(elements.locationResults.hidden, true);
assert.match(elements.searchStatus.textContent, /unavailable.*coordinates/);
await search('Mumbai');
assert.equal(elements.locationResults.hidden, true);
assert.match(elements.searchStatus.textContent, /No matching locations/);
assert.equal(elements.locationHeading.textContent, 'Sunset in Patiala');
const beforeCoordinates = locationQueries.length;
await search('26.1445, 91.7362');
assert.equal(locationQueries.length, beforeCoordinates);
elements.locationForm.listeners.submit(submit);
await flush();
assert.equal(elements.score.textContent, '—');
assert.equal(elements.confidence.hidden, true);
assert.match(elements.forecastMessage.textContent, /rate limit/);
assert.equal(elements.readingNotes.hidden, true);
localStorage.setItem('lastlight-location', JSON.stringify({ name: 'Invalid', point: [52.5, 13.4] }));
assert.equal(elements.saveRating.textContent, 'Save rating');
globalThis.location = { protocol: 'https:' };
await import('./lastlight/app.mjs?reload=invalid');
assert.equal(elements.saveRating.textContent, 'Submit rating');
assert.equal(elements.locationHeading.textContent, 'Sunset in New Delhi');
assert.equal(elements.locationQuery.value, 'New Delhi');
const locate = elements.useLocation.listeners.click;
let reverseCalls = 0;
const previousFetch = globalThis.fetch;
globalThis.fetch = async url => {
  reverseCalls++;
  const parsed = new URL(url);
  assert.equal(parsed.origin + parsed.pathname, 'https://photon.komoot.io/reverse');
  assert.equal(parsed.searchParams.get('lat'), '12.935');
  assert.equal(parsed.searchParams.get('lon'), '77.624');
  return Response.json({ features: [{ properties: {
    countrycode: 'IN', name: 'Private building', osm_key: 'building', locality: 'Koramangala',
    city: 'Bengaluru', state: 'Karnataka',
  } }] });
};
navigator.geolocation = { getCurrentPosition: (_, reject) => reject({ code: 1 }) };
await locate();
assert.match(elements.searchStatus.textContent, /Location access is off/);
assert.equal(elements.locationQuery.value, 'New Delhi');
assert.equal(elements.useLocation.disabled, false);
const device = { coords: { latitude: 12.93491, longitude: 77.62432 } };
let finish;
navigator.geolocation.getCurrentPosition = resolve => { finish = resolve; };
const pending = locate();
elements.locationQuery.listeners.input();
finish(device);
await pending;
assert.equal(reverseCalls, 0);
navigator.geolocation.getCurrentPosition = resolve => resolve(device);
await locate();
assert.equal(reverseCalls, 1);
assert.equal(elements.locationHeading.textContent, 'Sunset in Koramangala');
assert.equal(elements.locationQuery.value, 'Koramangala, Bengaluru, Karnataka');
assert.deepEqual(JSON.parse(localStorage.getItem('lastlight-location')), {
  name: 'Koramangala, Bengaluru, Karnataka', point: [12.935, 77.624],
});
globalThis.fetch = async () => Response.json({ features: [] });
await locate();
assert.match(elements.searchStatus.textContent, /identify your area/);
assert.equal(elements.locationQuery.value, 'Koramangala, Bengaluru, Karnataka');
delete navigator.geolocation;
globalThis.fetch = previousFetch;
console.log('Location search, favourites, reload, samples and forecast cache flows passed');

const archivedCalls = [];
globalThis.fetch=async url=>{
 const parsed=new URL(url);
 assert.equal(parsed.hostname,'single-runs-api.open-meteo.com');
 assert.ok(!parsed.searchParams.has('start_date'));
 archivedCalls.push(parsed.searchParams.get('run'));
 parsed.searchParams.set('start_date',elements.historyDay.value);
 return providerResponse(parsed.href);
};
elements.historyLead.value='180';
await search('30.340, 76.387');
buttons[0].listeners.click();
await flush();
assert.match(elements.status.textContent,/Replay/);
assert.equal(elements.confidence.hidden, true);
assert.equal(elements.historyDay.value,'2026-12-10');
assert.match(elements.feedbackTitle.textContent, /10 Dec/);
assert.equal(elements.shareNote.hidden, false);
assert.match(elements.shareNote.textContent, /By submitting, you agree.*exact coordinates/);
assert.doesNotMatch(elements.shareNote.textContent, /matching forecasts/);
assert.doesNotMatch(html.match(/<section id="feedback"[\s\S]*?<\/section>/)[0], /type="checkbox"|localRating|Save on this device/);
assert.equal(elements.feedbackForm.hidden, false);
assert.equal(elements.rateReminder.hidden, false);
elements.historyDay.validity = { valid: true };
elements.historyDay.value = '2026-12-08';
elements.historyDay.listeners.change();
assert.match(elements.feedbackTitle.textContent, /8 Dec/);
assert.equal(elements.shareNote.hidden, false);
assert.equal(elements.skyExtras.open, false);
elements.historyDay.value = '2026-12-09';
const beforeDateChange = archivedCalls.length;
elements.historyDay.listeners.change();
assert.match(elements.feedbackTitle.textContent, /9 Dec/);
assert.equal(elements.feedbackForm.hidden, false);
assert.equal(elements.shareNote.hidden, false);
assert.equal(elements.saveRating.hidden, false);
assert.match(elements.title.textContent, /Ready to replay/);
assert.equal(archivedCalls.length, beforeDateChange);
for(const [date,lead,expected,count] of [
 ['2026-12-09',180,'2026-12-09T00:00',3],
 ['2026-12-09',360,'2026-12-08T18:00',3],
 ['2026-12-09',45,'2026-12-09T00:00',3],
 ['2025-12-09',180,'2025-12-09T00:00',1],
 ['2026-12-09',180,null,0]]){
 const before=archivedCalls.length;
 elements.historyDay.value=date;
 elements.historyLead.value=String(lead);
 elements.locationForm.listeners.submit(submit);
 await flush();
 assert.match(elements.status.textContent,/Replay/);
 assert.match(elements.forecastMessage.textContent, /replay/);
 assert.equal(elements.confidenceReason.textContent, '');
 if (count === 1) {
   assert.equal(elements.experimentalDetailScore.textContent, '—');
   assert.match(elements.experimentalSky.textContent, /missing/);
   assert.equal(elements.experimentalMethod.textContent, '');
 }
 assert.match(elements.feedbackTitle.textContent, /9 Dec/);
 assert.equal(elements.feedback.hidden, false);
 assert.equal(archivedCalls.length-before,count);
 if(count) assert.equal(archivedCalls.at(-1),expected);
}
clock = sunset('2026-12-11', ...point).time;
buttons[1].listeners.click();
await flush();
assert.equal(elements.historyDay.value,'2026-12-11');
assert.match(elements.status.textContent,/Replay/);
assert.match(elements.haze.textContent,/Replay uses a fixed haze/);
assert.doesNotMatch(elements.copy.textContent,/unavailable|CAMS/);
assert.match(elements.feedbackTitle.textContent, /30\.34, 76\.387.*11 Dec/);
assert.equal(elements.feedback.hidden, false);
assert.equal(elements.rateReminder.hidden, false);
assert.match(elements.shareNote.textContent, /matching forecasts/);
const observationKey = 'saanjh-evening/30.34,76.387/2026-12-11';
const readRating = () => JSON.parse(localStorage.getItem(observationKey));
assert.equal(elements.shareNote.hidden, false);
const sharedRequests = [];
globalThis.fetch = async (url, options) => {
  assert.equal(url, '/api/ratings');
  assert.equal(options.method, 'POST');
  sharedRequests.push(JSON.parse(options.body));
  return sharedRequests.length === 1 ? new Response('', { status: 503 }) : Response.json({ result: 'shared' });
};
await elements.skipRating.listeners.click();
assert.equal(sharedRequests.length, 0);
assert.equal(elements.shareRating.hidden, true);
assert.equal(elements.shareNote.hidden, true);
assert.equal(elements.rateReminder.hidden, true);
assert.equal(readRating().stars, null);
assert.equal(elements.exportRatings.hidden, true);
elements.editRating.listeners.click();
await elements.feedbackForm.listeners.submit(submit);
assert.equal(ratings[0].validationShown, true);
assert.equal(sharedRequests.length, 0);
assert.equal(readRating().stars, null);
ratings.value = '4';
elements.skyType.value = 'clouds';
elements.skyPhoto.files = [{ name: 'private.jpg', type: 'image/jpeg', size: 100 }];
elements.skyPhoto.listeners.change();
assert.match(elements.shareNote.textContent, /resized copy/);
assert.equal(elements.saveRating.textContent, 'Submit rating and photo');
elements.skyPhoto.files = [];
elements.clearPhoto.listeners.click();
assert.doesNotMatch(elements.shareNote.textContent, /photo/);
assert.equal(elements.saveRating.textContent, 'Submit rating');
assert.equal(sharedRequests.length, 0);
await elements.feedbackForm.listeners.submit(submit);
assert.equal(sharedRequests.length, 1);
assert.equal(sharedRequests[0].consent, true);
assert.equal(readRating().stars, 4);
assert.equal(readRating().observedAt, sunset('2026-12-11', ...point).time);
assert.equal(readRating().forecasts.length, 1);
assert.equal(readRating().forecasts[0].fetchedAt, now);
assert.equal(readRating().forecasts[0].kind, 'live');
assert.equal(readRating().photo, null);
assert.doesNotMatch(localStorage.getItem(observationKey), /private.jpg/);
assert.equal(elements.exportRatings.hidden, false);
assert.equal(elements.feedbackForm.hidden, true);
assert.equal(elements.shareRating.hidden, false);
assert.equal(elements.shareNote.hidden, false);
assert.match(elements.feedbackStatus.textContent, /could not be confirmed/);
assert.equal(elements.shareRating.disabled, false);
await elements.shareRating.listeners.click();
assert.equal(sharedRequests.length, 2);
assert.deepEqual(sharedRequests[0], sharedRequests[1]);
assert.equal(sharedRequests[0].entry.photo, null);
assert.ok(!('photoJpeg' in sharedRequests[0]) && !('photoConsent' in sharedRequests[0]));
assert.doesNotMatch(JSON.stringify(sharedRequests[0]), /private.jpg|warmFraction|meanSaturation/);
assert.equal(elements.shareRating.hidden, true);
assert.equal(elements.shareNote.hidden, true);
assert.match(elements.feedbackStatus.textContent, /received by Saanjh/);
elements.editRating.listeners.click();
assert.equal(elements.shareNote.hidden, false);
clock += 1000;
await elements.feedbackForm.listeners.submit(submit);
await flush();
assert.equal(sharedRequests.length, 3);
assert.equal(sharedRequests[2].id, sharedRequests[0].id);
assert.equal(sharedRequests[2].entry.observedAt, clock);
// Attaching opts into photo sharing on submit. Retain the resized JPEG only in memory for retries.
elements.editRating.listeners.click();
let closed = false;
globalThis.createImageBitmap = async () => ({ width: 3000, height: 1500, close() { closed = true; } });
const canvas = { getContext: () => ({
  drawImage() {}, getImageData: () => ({ data: new Uint8ClampedArray([255, 80, 0, 255, 0, 0, 0, 255]) }),
}), toDataURL: () => 'data:image/jpeg;base64,ZmFrZQ==' };
document.createElement = () => canvas;
elements.skyPhoto.files = [{ name: 'private.jpg', type: 'image/jpeg', size: 200 }];
elements.skyPhoto.listeners.change();
assert.equal(sharedRequests.length, 3);
assert.match(elements.shareNote.textContent, /resized copy/);
elements.cloudMatch.value = 'less';
const photoRequests = [];
globalThis.fetch = async (url, options) => {
  assert.equal(url, '/api/ratings');
  photoRequests.push(JSON.parse(options.body));
  return photoRequests.length === 1 ? Response.json({ result: 'rating_only' }, { status: 503 })
    : Response.json({ result: 'shared_with_photo' });
};
clock += 1000;
await elements.feedbackForm.listeners.submit(submit);
await flush();
assert.equal(canvas.width, 1024);
assert.equal(canvas.height, 512);
assert.ok(closed);
assert.deepEqual(readRating().photo, { warmFraction: 1, meanSaturation: 1 });
assert.equal(photoRequests[0].consent, true);
assert.equal(photoRequests[0].photoConsent, true);
assert.equal(photoRequests[0].photoJpeg, 'ZmFrZQ==');
assert.equal(photoRequests[0].entry.cloudMatch, 'less');
assert.doesNotMatch(JSON.stringify(localStorage), /ZmFrZQ==|private.jpg/);
assert.match(elements.feedbackStatus.textContent, /photo upload failed/);
assert.match(elements.shareRating.textContent, /with photo/);
assert.match(elements.shareNote.textContent, /resized copy/);
await elements.shareRating.listeners.click();
assert.deepEqual(photoRequests[0], photoRequests[1]);
assert.match(elements.feedbackStatus.textContent, /Private photo received/);
assert.equal(elements.shareRating.hidden, true);
let download;
URL.createObjectURL = blob => { download = blob; return 'blob:test'; };
document.createElement = () => ({ click() {} });
elements.exportRatings.listeners.click();
const downloaded = await download.text();
assert.deepEqual(JSON.parse(downloaded).entries, [readRating()]);
elements.editRating.listeners.click();
assert.doesNotMatch(elements.shareNote.textContent, /photo/);
assert.equal(elements.saveRating.textContent, 'Submit rating');
elements.skyPhoto.files = [{ name: 'unsent.jpg', type: 'image/jpeg', size: 100 }];
elements.skyPhoto.listeners.change();
elements.historyDay.value = '2026-12-09';
elements.historyDay.listeners.change();
assert.equal(elements.feedbackForm.hidden, false);
ratings.value = '2';
assert.equal(photoRequests.length, 2);
assert.doesNotMatch(elements.shareNote.textContent, /photo/);
assert.equal(elements.cloudField.hidden, true);
const unpaired = [];
globalThis.fetch = async (url, options) => {
  assert.equal(url, '/api/ratings');
  unpaired.push(JSON.parse(options.body));
  return Response.json({result:'shared'});
};
await elements.feedbackForm.listeners.submit(submit);
assert.equal(unpaired.length, 1);
assert.deepEqual(unpaired[0].entry.forecasts, []);
assert.equal(unpaired[0].entry.cloudMatch, null);
assert.equal(unpaired[0].consent, true);
assert.equal(unpaired[0].photoJpeg, undefined);
assert.equal(elements.feedbackStatus.textContent, 'Rating received by Saanjh.');
assert.match(elements.feedbackTitle.textContent, /9 Dec/);
assert.equal(JSON.parse(localStorage.getItem(observationKey.replace('12-11', '12-09'))).stars, 2);
assert.equal(readRating().stars, 4);
assert.equal(sharedRequests.length, 3);
assert.equal(elements.shareRating.hidden, true);
clock = sunset('2026-12-12', ...point).time + 1;
elements.historyDay.value = '2026-12-12';
elements.historyDay.listeners.change();
assert.match(elements.feedbackTitle.textContent, /12 Dec/);
assert.equal(elements.feedbackForm.hidden, false);
globalThis.fetch=providerResponse;
buttons[2].listeners.click();
await flush();
assert.doesNotMatch(elements.status.textContent,/Replay/);
assert.equal(elements.feedback.hidden, true);
assert.equal(elements.rateReminder.hidden, true);
console.log('Replay passed');

const endpoint = spawnSync('python', ['-B', '-c', `
import copy, io, json, sys
from unittest.mock import patch
from api import ratings, evaluate
from community import report
payload = json.load(sys.stdin)
def submit(data):
    body = json.dumps(data).encode()
    env = {"REQUEST_METHOD":"POST", "CONTENT_TYPE":"application/json",
           "CONTENT_LENGTH":str(len(body)), "wsgi.input":io.BytesIO(body)}
    result = []
    ratings.app(env, lambda code, headers: result.append(code))
    return result[0]
with patch.object(ratings, "store") as write:
    for edit in ({"consent":False}, {"entry":dict(payload["entry"],forecasts=None)},
                 {"entry":dict(payload["entry"],photo={"warmFraction":1})}):
        assert submit(dict(payload, **edit)).startswith("400")
    bad = copy.deepcopy(payload)
    bad["entry"]["forecasts"][0]["kind"] = "replay"
    assert submit(bad).startswith("400")
    write.assert_not_called()
    assert submit(payload).startswith("200")
    path, body = write.call_args.args
    assert payload["id"] not in path and "76.387" not in path
    assert submit(payload).startswith("200") and write.call_args.args == (path, body)
    entry = json.loads(body)
    summary = report([("observer",entry)])
    assert summary["ratings"] == 1
    assert summary["comparisons"]["180"]["paired"]["overall"]["events"] == 1
    assert "brier_reduction_v04_to_v05" in summary["comparisons"]["180"]
    assert "training_pending" in summary["comparisons"]["latest"]
    assert "76.387" not in json.dumps(summary)
    write.side_effect = OSError()
    assert submit(payload).startswith("503")
with patch.dict("os.environ", {"CRON_SECRET":"synthetic"}), patch.object(evaluate,"store") as store, \
     patch.object(evaluate, "shared_entries", return_value=[("observer",entry)]):
    env = {"REQUEST_METHOD":"GET"}
    statuses = []
    evaluate.app(env, lambda code, headers: statuses.append(code))
    store.assert_not_called()
    env["HTTP_AUTHORIZATION"] = "Bearer synthetic"
    evaluate.app(env, lambda code, headers: statuses.append(code))
    assert statuses == ["401 Unauthorized", "200 OK"]
    assert store.call_args.args[0].startswith("reports/")
    assert json.loads(store.call_args.args[1])["ratings"] == 1
`], { encoding: 'utf8', input: JSON.stringify(sharedRequests[0]) });
assert.equal(endpoint.status, 0, endpoint.stderr);
console.log('Consent on submit, private payload, retry, shared forecast validation and paired evaluation passed');

const imported = spawnSync('python', ['-B', '-c', `
import json, sys, copy
from datetime import datetime
from feedback import import_feedback
from photo_references import observation_reviews
from records import connect, dataset
from learn import audit_scores
bundle, previous, profiled = json.load(sys.stdin)
db = connect(":memory:")
now = datetime.fromisoformat("2026-12-12T10:00:00+05:30")
def load(b):
    return import_feedback(db, b, "test", now)
for field, value in (("kind", "replay"), ("fetchedAt", bundle["entries"][0]["observedAt"]),
                     ("index", 0), ("point", [25, 78])):
    invalid = copy.deepcopy(bundle)
    invalid["entries"][0]["forecasts"][0][field] = value
    try:
        load(invalid)
        raise AssertionError(field)
    except ValueError:
        pass
    assert db.execute("SELECT count(*) FROM ratings").fetchone()[0] == 0
early = copy.deepcopy(bundle)
early["entries"][0]["observedAt"] = early["entries"][0]["forecasts"][0]["time"] - 1
try:
    load(early)
    raise AssertionError("Ratings before sunset should be rejected")
except ValueError:
    pass
assert load(bundle) == (1, 1) and load(bundle) == (0, 0)
old = copy.deepcopy(bundle)
old["entries"][0]["forecasts"][0].update(version="india-0.4", index=profiled["v04_index"])
assert load(old) == (0, 1)
for version, fixture, key in (("india-0.2", previous, "v02_index"), ("india-0.3", profiled, "v03_index")):
    old = copy.deepcopy(bundle)
    snap = old["entries"][0]["forecasts"][0]
    snap.update(version=version, index=fixture[key], data=fixture["data"])
    raw = snap["data"]
    raw["points"] = raw["points"][:6]
    for source in ("windows", "models"):
        del raw[source]["icon_global"]
    for name, phases in raw["windows"].items():
        raw["models"][name] = raw["models"][name][:6]
        phases.pop("0")
        for offset in phases:
            phases[offset] = phases[offset][:6]
    assert load(old) == (0, 1)
rows = dataset(db, 180, compare_haze=True)
assert len(rows)==1 and rows[0]["y"]==1 and "photo" not in rows[0]["f"]
assert not dataset(db, 45) and not dataset(db, 180, "replay")
audit = audit_scores(rows)
assert audit["icon_and_side_views"]["events"] == 1
assert {"v01", "v02", "v03", "centre", "v04", "v05"} <= audit["overall"].keys()
aerosol = audit["aerosol"]
assert aerosol["paired_events"]==1 and aerosol["cams"]["brier"] != aerosol["fixed"]["brier"]
assert tuple(db.execute("SELECT sky,warm_fraction,saturation FROM observation_details").fetchone())==("clouds",1,1)
pool = [dict(image_id=i, photo=(i/5, i/5)) for i in range(6)]
review, = observation_reviews(db, rows, pool)
assert review["worthwhile"] == 1 and review["score"] == bundle["entries"][0]["forecasts"][0]["index"]
assert [r["image_id"] for r in review["matches"]] == [5, 4, 3]
`], { cwd: 'sunset_model', encoding: 'utf8', input: JSON.stringify([JSON.parse(downloaded), fixedHeights, full]) });
assert.equal(imported.status, 0, imported.stderr);
console.log('Rating, photo reference matching, export, Python import and paired aerosol audit passed');

const later = { ...full, day: '2026-12-12', time: full.time + 86400000 };
for (const minutes of [430, 239, 200, 60, 15]) {
  retainForecast({ ...later, fetchedAt: later.time - minutes * 60000 });
}
const retained = JSON.parse(localStorage.getItem(observationKey.replace('11', '12'))).forecasts;
assert.deepEqual(retained.map(f => (f.time - f.fetchedAt) / 60000), [15, 60, 200, 430]);

// Synthetic outcomes exercise the validation gate. They are never saved as real ratings.
const history = Array.from({ length: 40 }, (_, i) => {
  const elapsed = (40 - i) * 86400000;
  const time = full.time - elapsed;
  const day = new Date(time).toISOString().slice(0, 10);
  return { day, point, observedAt: time + 3600000, stars: i % 4 ? 4 : 2,
    forecasts: [{ ...full, time, day, fetchedAt: now - elapsed, index: 30 }] };
});
const current = { ...full, index: 30 };
assert.equal(personalOutlook(current, history.slice(0, 34)), null);
assert.equal(personalOutlook(current, history.map(e => ({ ...e, stars: 5 }))), null);
assert.equal(personalOutlook(current, history.map(e => ({ ...e, observedAt: now - 1 }))), null);
assert.equal(personalOutlook({ ...current, kind: 'replay' }, history), null);
assert.equal(personalOutlook({ ...current, fetchedAt: full.time - 1200000 }, history), null);
assert.equal(personalOutlook({ ...current, point: [28.614, 77.209] }, history), null);
assert.ok(personalOutlook(current, history).estimate > .5);
// At a perfect 50/50 frequency the correction chases the preceding outcome.
assert.equal(personalOutlook(current, history.map((e, i) => ({ ...e, stars: i % 2 ? 4 : 2,
  forecasts: [{ ...e.forecasts[0], index: 50 }] }))), null);
console.log('Decision times, personal prediction and date-ordered safeguards passed');
