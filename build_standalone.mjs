import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { cityPages } from './city_pages.mjs';

const pwa = new URL('./lastlight/', import.meta.url);
const output = new URL('./Lastlight-Forecast.html', import.meta.url);
const readText = file => readFileSync(file, 'utf8').replace(/\r\n/g, '\n');
const asset = (name, type) => {
  const base64 = readFileSync(new URL(name, pwa)).toString('base64');
  return `data:${type};base64,${base64}`;
};

const modules = ['model.mjs', 'weather.mjs', 'outlook.mjs', 'feedback.mjs', 'app.mjs'].map(name =>
  readText(new URL(name, pwa))
    .replace(/^import [^\n]+\n/gm, '')
    .replace(/^export /gm, '')
    .replace(/^if \('serviceWorker' in navigator[^\n]*\n[^\n]*\n}\n/m, ''),
);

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
const html = home
  .replace('href="./"', 'href="#"')
  .replaceAll('href="sunset-in-', 'href="https://saanjh.aayushbindal.me/sunset-in-')
  .replace('<link rel="manifest" href="app.webmanifest">\n', '')
  .replaceAll('href="icon-192.png"', `href="${asset('icon-192.png', 'image/png')}"`)
  .replaceAll('src="punjab.webp"', `src="${asset('punjab.webp', 'image/webp')}"`)
  .replace('<script type="module" src="./app.mjs"></script>', () =>
    `<script type="module">\n${modules.join('\n\n')}\n</script>`,
  );

if (!existsSync(output) || readText(output) !== html) {
  if (process.argv.includes('--check')) {
    console.error('Lastlight-Forecast.html is out of sync. Run node build_standalone.mjs.');
    process.exitCode = 1;
  } else {
    writeFileSync(output, html);
  }
}
