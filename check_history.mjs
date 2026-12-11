import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { forecast, samplePoints, sunset } from './lastlight/model.mjs';
import { fetchForecast, readCoordinate, sites, upcomingDays } from './lastlight/weather.mjs';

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
      n=4 if j==0 else 6
      models={k:[sample() for _ in range(n)] for k in ["ecmwf_ifs","gfs_global"][:1 if j==1 else 2]}
      windows={k:{str(o):[sample() for _ in range(6)] for o in [-15,10][:1 if j==2 else 2]} for k in models}
      data=dict(models=models,windows=windows,aod=None if j==3 else random.uniform(0,2),points=points)
      result=forecast(data,t,b,180)
      rows.append(dict(day=day.isoformat(),time=round(t.timestamp()*1000),bearing=b,data=data,
        result={k:result[k] for k in ("index","verdict","legacy_index","model_indices","phases","mode")}))
print(json.dumps(rows))
`], { cwd: 'sunset_model', encoding: 'utf8', maxBuffer: 1024 * 1024 * 12 });
assert.equal(fixtures.status, 0, fixtures.stderr);
const rows = JSON.parse(fixtures.stdout);
for (const { day, time, bearing, data, result } of rows) {
  assert.deepEqual(sunset(day, ...data.points[0]), { time, bearing });
  assert.deepEqual(samplePoints(...data.points[0], bearing), data.points);
  const browser = forecast(data, bearing);
  for (const key of Object.keys(result)) assert.deepEqual(browser[key], result[key], key);
}
console.log(rows.length + ' browser/Python parity cases passed');

assert.deepEqual(readCoordinate('30.340, 76.387'), sites['Patiala, Punjab']);
assert.throws(() => readCoordinate('39, 77'));
assert.deepEqual(upcomingDays(Date.parse('2026-12-11T19:00:00+05:30'), sites['Patiala, Punjab']),
  ['2026-12-12','2026-12-13','2026-12-14']);

const now = Date.parse('2026-12-11T13:20:00+05:30');
const fixedClock = () => now;
function providerResponse(url, { broken, limited } = {}) {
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
  return Response.json(latitude.map((lat, i) => ({
    latitude: lat, longitude: longitude[i],
    hourly: {
      time: times, cloud_cover_low: times.map(() => 3), cloud_cover_mid: times.map(() => 12),
      cloud_cover_high: times.map(() => i === 0 ? 80 : 10),
      relative_humidity_2m: times.map(() => 60), precipitation: times.map(() => 0),
    },
  })));
}

const point = sites['Patiala, Punjab'];
const full = await fetchForecast('2026-12-11', point, { fetchData: providerResponse, clock: fixedClock });
assert.equal(full.phases.length, 3);
assert.equal(Object.keys(full.model_indices).length, 2);
assert.ok(full.index >= 65);
const partial = await fetchForecast('2026-12-11', point, {
  fetchData: url => providerResponse(url, { broken: true }), clock: fixedClock,
});
assert.equal(Object.keys(partial.model_indices).length, 1);
assert.equal(partial.data.aod, null);
assert.equal(partial.warnings.length, 2);
await assert.rejects(fetchForecast('2026-12-11', point, {
  fetchData: url => providerResponse(url, { limited: true }), clock: fixedClock,
}), /rate limit/);
console.log('Full, partial and rejected provider responses passed');

const html = readFileSync('lastlight/index.html', 'utf8');
assert.doesNotMatch(html.split('</header>')[0], /id="sampleMode"/);
const element = () => ({
  textContent: '', listeners: {}, value: '', hidden: false, children: [],
  setAttribute() {}, focus() {},
  append(child) { this.children.push(child); },
  replaceChildren() { this.children = []; },
  addEventListener(type, handler) { this.listeners[type] = handler; },
});
const elements = Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m => [m[1], element()]));
const buttons = Array.from({ length: 4 }, element);
const document = {
  getElementById: id => elements[id], querySelectorAll: () => buttons, createElement: element,
  body: { dataset: {}, style: { setProperty() {} } },
};
let calls = 0, rateLimited = false;
let clock = now;
let resolveSlowSearch;
const locationQueries = [];
const cityResult = { name: 'Mysuru', admin1: 'Karnataka', admin2: 'Mysuru',
  latitude: 12.29791, longitude: 76.63925, country_code: 'IN' };
Object.assign(globalThis, { document, localStorage: {
  getItem(key) { return this[key] ?? null; }, setItem(key, value) { this[key] = value; },
  removeItem(key) { delete this[key]; },
}, fetch(url) {
  const { hostname, searchParams } = new URL(url);
  if (hostname === 'geocoding-api.open-meteo.com') {
    assert.equal(searchParams.get('countryCode'), 'IN');
    const query = searchParams.get('name');
    locationQueries.push(query);
    if (query === 'Slow city') return new Promise(resolve => { resolveSlowSearch = resolve; });
    assert.ok(['Mys', '570001'].includes(query));
    return Promise.resolve(Response.json({ results: [cityResult, { ...cityResult, country_code: 'NP' }] }));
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
assert.equal(calls, 0);
assert.equal(elements.locationHeading.textContent, 'Sunset in New Delhi');
assert.match(elements.time.textContent, /^\d/);
assert.deepEqual(buttons.map(button => button.textContent),
  ['Thu 10 Dec', 'Fri 11 Dec', 'Sat 12 Dec', 'Sun 13 Dec']);
elements.locationForm.listeners.submit(submit);
await flush();
assert.equal(calls, 3);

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
await search('570001');
assert.equal(elements.locationResults.hidden, false);
assert.equal(elements.locationResults.children.length, 1);
const [result] = elements.locationResults.children[0].children;
assert.equal(result.textContent, 'Mysuru, Karnataka');
result.listeners.click();
assert.equal(elements.locationHeading.textContent, 'Sunset in Mysuru');
assert.equal(elements.locationResults.hidden, true);
elements.locationQuery.value = 'Unsubmitted search';
await import('./lastlight/app.mjs?reload=city');
assert.equal(elements.locationHeading.textContent, 'Sunset in Mysuru');
assert.equal(elements.locationQuery.value, 'Mysuru, Karnataka');
await search('30.340, 76.387');
await import('./lastlight/app.mjs?reload=coordinates');
assert.equal(elements.locationHeading.textContent, 'Sunset at your coordinates');
assert.equal(elements.locationQuery.value, '30.34, 76.387');
resolveSlowSearch(Response.json({ results: [cityResult] }));
await staleSearch;
assert.equal(elements.locationResults.hidden, true);
assert.equal(calls, 3);

await search('Patiala');
assert.equal(elements.locationHeading.textContent, 'Sunset in Patiala');
elements.locationForm.listeners.submit(submit);
await flush();
assert.equal(elements.score.textContent, full.index);
assert.equal(calls, 6);
elements.locationForm.listeners.submit(submit);
await flush();
assert.equal(calls, 6);
const savedPatiala = localStorage.getItem('lastlight-location');
elements.help.open = true;
elements.sampleMode.listeners.click();
assert.equal(elements.help.open, false);
assert.equal(elements.locationPicker.hidden, true);
assert.equal(elements.score.textContent, 78);
assert.equal(elements.status.textContent, 'Sample data');
assert.equal(localStorage.getItem('lastlight-location'), savedPatiala);
buttons[1].listeners.click();
assert.equal(elements.score.textContent, 28);
assert.equal(calls, 6);
elements.liveMode.listeners.click();
await flush();
assert.equal(elements.locationPicker.hidden, false);
assert.match(elements.status.textContent, /^Cached/);
clock += 3 * 3600_000 + 1;
rateLimited = true;
elements.locationForm.listeners.submit(submit);
await flush();
assert.match(elements.status.textContent, /^Last saved/);
await search('Guwahati');
elements.locationForm.listeners.submit(submit);
await flush();
assert.equal(elements.score.textContent, '—');
assert.match(elements.details.textContent, /rate limit/);
localStorage.setItem('lastlight-location', JSON.stringify({ name: 'Invalid', point: [52.5, 13.4] }));
await import('./lastlight/app.mjs?reload=invalid');
assert.equal(elements.locationHeading.textContent, 'Sunset in New Delhi');
assert.equal(elements.locationQuery.value, 'New Delhi');
console.log('Location search and reload, samples and forecast cache flows passed');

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
await search('Patiala');
buttons[0].listeners.click();
await flush();
assert.match(elements.status.textContent,/Replay/);
assert.equal(elements.historyDay.value,'2026-12-10');
for(const [date,lead,expected,count] of [
 ['2026-12-09',180,'2026-12-09T00:00',2],
 ['2026-12-09',360,'2026-12-08T18:00',2],
 ['2026-12-09',45,'2026-12-09T00:00',2],
 ['2025-12-09',180,'2025-12-09T00:00',1],
 ['2026-12-09',180,null,0]]){
 const before=archivedCalls.length;
 elements.historyDay.value=date;
 elements.historyLead.value=String(lead);
 elements.locationForm.listeners.submit(submit);
 await flush();
 assert.match(elements.status.textContent,/Replay/);
 assert.equal(archivedCalls.length-before,count);
 if(count) assert.equal(archivedCalls.at(-1),expected);
}
clock = Date.parse('2026-12-11T19:00:00+05:30');
buttons[1].listeners.click();
await flush();
assert.equal(elements.historyDay.value,'2026-12-11');
assert.match(elements.status.textContent,/Replay/);
globalThis.fetch=providerResponse;
elements.historyToggle.listeners.click();
await flush();
assert.doesNotMatch(elements.status.textContent,/Replay/);
console.log('Replay passed');
