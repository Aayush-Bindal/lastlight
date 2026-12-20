import { readFileSync } from 'node:fs';

export function standalonePage(home, pwa, readText) {
  const asset = (name, type) => {
    const base64 = readFileSync(new URL(name, pwa)).toString('base64');
    return `data:${type};base64,${base64}`;
  };

  const modules = ['model.mjs', 'weather.mjs', 'outlook.mjs', 'feedback.mjs', 'experimental-data.mjs', 'experimental.mjs', 'app.mjs'].map(name =>
    readText(new URL(name, pwa))
      .replace(/^import [^\n]+\n/gm, '')
      .replace(/^export /gm, '')
      .replace(/^if \('serviceWorker' in navigator[^\n]*\n[^\n]*\n}\n/m, ''),
  );

  return home
    .replace('href="./"', 'href="#"')
    .replaceAll('href="sunset-in-', 'href="https://saanjh.aayushbindal.me/sunset-in-')
    .replace('<link rel="manifest" href="app.webmanifest">\n', '')
    .replaceAll('href="icon-192.png"', `href="${asset('icon-192.png', 'image/png')}"`)
    .replaceAll('src="punjab.webp"', `src="${asset('punjab.webp', 'image/webp')}"`)
    .replace('<script type="module" src="./app.mjs"></script>', () =>
      `<script type="module">\n${modules.join('\n\n')}\n</script>`,
    );
}
