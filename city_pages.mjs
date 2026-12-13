// A city URL serves the predictor itself. Keep the logo, controls, forecast
// logic and accessibility fixes in lastlight/index.html for every URL.
const tips = {
  delhi: 'Check the haze estimate and cloud cover over New Delhi. For Noida, Gurugram or another part of NCR, search by PIN code.',
  mumbai: 'Watching from the waterfront? Check the sunset bearing for a clear view over the Arabian Sea and the forecast for clouds above it.',
  bengaluru: 'In Bengaluru, trees and buildings can hide the western horizon. Check the bearing and watch the clouds above the skyline for colour.',
};

export function* cityPages(home) {
  const homeTitle = home.match(/<title>([^<]+)<\/title>/)[1];
  const links = /<a href="(sunset-in-([a-z]+)\.html)" data-point="[^"]+"[^>]*>([^<]+)<\/a>/g;
  for (const [link, file, slug, name] of home.matchAll(links)) {
    const tip = tips[slug];
    if (!tip) throw new Error('Missing forecast guidance for ' + slug);
    const title = 'Sunset in ' + name + ' – Time, Direction &amp; Colour Forecast | Saanjh';
    const description = 'Check sunset time in ' + name + ' and see whether to step outside. ' + tip;
    const page = home
      .replace('<body>', '<body data-home-title="' + homeTitle + '">')
      .replace(/<title>.*<\/title>/, '<title>' + title + '</title>')
      .replace(/(<meta property="og:title" content=")[^"]+/, '$1' + title)
      .replace(/(<meta (?:name="description"|property="og:description") content=")[^"]+/g, '$1' + description)
      .replace(/((?:rel="canonical" href|property="og:url" content)="[^"]+\/)/g, '$1' + file)
      .replace('<span id="region">India', '<span id="region">' + name)
      .replace('<p id="introText">', '<p id="cityTip">' + tip + '</p>\n<p id="introText" hidden>')
      .replace(/(id="placeName">|value="|id="locationHeading" tabindex="-1">Sunset in )New Delhi/g, '$1' + name)
      .replace(link, link.replace('<a ', '<a aria-current="page" '));
    yield [file, page];
  }
}
