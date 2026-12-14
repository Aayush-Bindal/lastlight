import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { cityPages } from './tools/city_pages.mjs';
import { standalonePage } from './tools/standalone.mjs';

const pwa = new URL('./lastlight/', import.meta.url);
const output = new URL('./Lastlight-Forecast.html', import.meta.url);
const readText = file => readFileSync(file, 'utf8').replace(/\r\n/g, '\n');
const home = readText(new URL('index.html', pwa));
for (const [file, page] of cityPages(home)) {
  const path = new URL(file, pwa);
  if (process.argv.includes('--check')) {
    if (existsSync(path) && readText(path) !== page) {
      throw new Error(file + ' is stale. Run node build_standalone.mjs.');
    }
  } else {
    writeFileSync(path, page);
  }
}
const html = standalonePage(home, pwa, readText);
if (!existsSync(output) || readText(output) !== html) {
  if (process.argv.includes('--check')) {
    console.error('Lastlight-Forecast.html is out of sync. Run node build_standalone.mjs.');
    process.exitCode = 1;
  } else {
    writeFileSync(output, html);
  }
}
