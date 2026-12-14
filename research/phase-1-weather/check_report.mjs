// Exercise both selectors on the generated standalone report without a browser dependency.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const html = readFileSync(new URL('../../local-data/weather-study/report.html', import.meta.url), 'utf8');
const source = {
  options: [],
  add(option) {
    this.options.push(option.value);
    this.value ??= option.value;
  }
};
const test = { value: 'future' };
const results = {};
const elements = { '#source': source, '#test': test, '#results': results };
runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)[1], {
  document: { querySelector: selector => elements[selector] },
  Option: class {
    constructor(label, value) { this.value = value; }
  }
}, { timeout: 1500 });
assert.deepEqual(source.options, ['gfs', 'era']);
const views = new Set();
for (source.value of source.options) {
  source.onchange();
  for (test.value of ['future', 'cities']) {
    test.onchange();
    const view = results.innerHTML;
    assert.match(view, /CatBoost misses/);
    assert.match(view, /Ranker/);
    assert.match(view, /Boston/);
    assert.doesNotMatch(view, /NaN|undefined|Infinity/);
    views.add(view);
  }
}
assert.equal(views.size, 4);
console.log('All four research report views passed.');
