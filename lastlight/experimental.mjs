import { sunsetTrees } from './experimental-data.mjs';

// Match research/v0_6/model.py. Each track runs from the viewer towards sunset.
function cloudFeatures(rows) {
  const avg = a => a.reduce((sum, v) => sum + v, 0) / a.length;
  const max = a => Math.max(...a);
  const tracks = [1, 6, 11].map(i => rows.slice(i, i + 5));
  const out = [];
  for (const [i, local] of rows[0].entries()) {
    const layers = tracks.map(path => path.map(cell => cell[i]));
    const near = layers.flatMap(path => path.slice(0, 2));
    const far = layers.flatMap(path => path.slice(2));
    const all = layers.flat(), centre = avg(all);
    const edges = layers.flatMap(path => path.slice(1).map((v, j) => Math.abs(v - path[j])));
    const barriers = layers.map(max);
    out.push(local, avg(near), avg(far), Math.sqrt(avg(all.map(v => (v - centre) ** 2))),
      avg(edges), avg(far) - local, Math.min(...barriers), max(barriers) - Math.min(...barriers));
  }
  const exposed = 1 - rows[0][0], overhead = max(rows[0].slice(1));
  const signals = tracks.map(path => {
    const near = path.slice(0, 2);
    const gap = 1 - max(path.map(cell => cell[0]));
    const nearGap = 1 - max(near.map(cell => cell[0]));
    const farGap = 1 - max(path.slice(2).flatMap(cell => cell.slice(0, 2)));
    const upper = avg(near.map(cell => max(cell.slice(1))));
    return [exposed * gap, nearGap * farGap, exposed * overhead * gap,
      exposed * upper * farGap, exposed * upper * (1 - upper), exposed * (farGap - nearGap)];
  });
  for (const i of signals[0].keys()) {
    const values = signals.map(s => s[i]);
    out.push(avg(values), max(values));
  }
  return out.map(Math.fround);
}

function treePrediction([scale, bias, trees], x) {
  let sum = 0;
  for (const [tests, leaves] of trees) {
    let index = 0;
    for (let i = 0; i < tests.length; i += 2) {
      if (x[tests[i]] > tests[i + 1]) index |= 1 << (i / 2);
    }
    sum += leaves[index];
  }
  return scale * sum + bias;
}

export function experimentalScore(cells) {
  if (!Array.isArray(cells) || cells.length !== 16) return null;
  const rows = Array.from(cells, c => [c?.low, c?.mid, c?.high]);
  if (rows.flat().some(v => !Number.isFinite(v) || v < 0 || v > 1)) return null;
  const x = cloudFeatures(rows);
  const { models, levels, percentile, weight } = sunsetTrees;
  let event = 0, order = 0;
  for (const [classifier, ranker] of models) {
    event += 1 / (1 + Math.exp(-treePrediction(classifier, x)));
    order += treePrediction(ranker, x);
  }
  const raw = (event / models.length + Math.min(1, Math.max(0, order / models.length))) / 2;
  const i = levels.findIndex(v => v >= raw);
  const rank = i < 0 ? percentile.at(-1) : i === 0 ? percentile[0] :
    percentile[i - 1] + (raw - levels[i - 1]) / (levels[i] - levels[i - 1]) * (percentile[i] - percentile[i - 1]);
  return 100 * (rank - weight * Math.max(0, rank - raw));
}
