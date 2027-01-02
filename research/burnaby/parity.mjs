import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { forecast } from '../../lastlight/model.mjs';
import { experimentalScore } from '../../lastlight/experimental.mjs';

const cases = JSON.parse(readFileSync(0, 'utf8'));
for (const {day, bearing, weather, standard, experimental} of cases) {
  const actual = forecast(weather, bearing);
  assert.equal(actual.index, standard, day);
  const comparison = experimentalScore(weather.models.gfs_global);
  assert.ok(Number.isFinite(comparison) && Math.abs(comparison - experimental) < 1e-6, day);
}
console.log(cases.length, 'pairs of website scores verified');
