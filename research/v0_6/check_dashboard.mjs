import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const read = file => readFileSync(new URL('../../local-data/saanjh-0.6/' + file, import.meta.url), 'utf8');
const html = read('comparison.html');
const nodes = {};
for (const [, id] of html.matchAll(/id="([a-z]+)"/g)) {
  nodes[id] = { style: {}, addEventListener(event, fn) { this[event] = fn; } };
}
nodes.protocol.value = 'transfer';
nodes.method.value = 'saanjh';
nodes.cut.value = 50;
runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)[1], {
  document: { getElementById: id => nodes[id] }
}, { timeout: 1500 });
for (const protocol of ['transfer', 'cities', 'future']) {
  nodes.protocol.value = protocol;
  nodes.protocol.input();
  const [header, ...rows] = read('temporal-' + protocol + '.csv').trim().split(/\r?\n/).map(line => line.split(','));
  const label = header.indexOf('good');
  const positives = rows.filter(row => +row[label] === 1).length;
  for (const method of ['saanjh', 'single', 'v05']) {
    nodes.method.value = method;
    nodes.method.input();
    const idx = header.indexOf(method);
    assert.ok(idx >= 0 && positives > 0);
    for (let cut = 0; cut <= 100; ++cut) {
      nodes.cut.value = cut;
      nodes.cut.input();
      const picks = rows.filter(row => Number(row[idx]) >= cut / 100);
      const hits = picks.filter(row => +row[label] === 1).length;
      assert.equal(nodes.hits.textContent, hits);
      assert.equal(nodes.misses.textContent, positives - hits);
      assert.equal(nodes.alarms.textContent, picks.length - hits);
      assert.doesNotMatch(nodes.summary.textContent + nodes.rows.innerHTML, /undefined|NaN|Infinity/);
    }
  }
}
console.log('All 909 dashboard settings matched the held-out predictions.');
