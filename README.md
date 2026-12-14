# Saanjh · Sunset forecasts for India

[Open Saanjh](https://saanjh.aayushbindal.me/) · [Offline HTML](Lastlight-Forecast.html) · [Research](research/README.md) · [Release history](archive/README.md)

Saanjh estimates how much colour to expect at sunset and when to step outside. Search for an Indian city, PIN code or coordinates. The first visit starts in New Delhi. The browser remembers your last location and favourites.

## Where things live

| Area | What to edit |
| --- | --- |
| [Website](lastlight/) | The installable web app, browser scoring, weather requests, service worker and public assets |
| [Forecast model](sunset_model/README.md) | Python scoring, solar geometry, CLI, local records and evaluation |
| [API](api/README.md) | Private rating and photo submissions, daily evaluation and manual imports |
| [Research](research/README.md) | Independent experiments, Stanford and Brown benchmarks, satellite analysis and results |
| [Tests](sunset_model/tests/) | Python model, API and research integration tests |
| [Build tools](tools/) | City pages and the standalone HTML generator |
| [Archive](archive/README.md) | Earlier releases and the original field study |
| `local-data/` | Private observations, datasets, models and generated reports, all ignored by Git |

Run the commands below from the repository root. The root scripts are the entry points for builds and browser checks. Edit the PWA sources in `lastlight/` to change the website. The build generates `Lastlight-Forecast.html`.

## Run locally

Open [Lastlight-Forecast.html](Lastlight-Forecast.html) directly in a browser for the self-contained version. For the installable progressive web app (PWA), run these commands from the repository root with Node.js 22+ and Python 3.10+.

```sh
node build_standalone.mjs
python -m http.server 8241 --bind 127.0.0.1 --directory lastlight
```

Open [localhost:8241](http://127.0.0.1:8241/) and use the browser's install control if available. Choose **About** and **Try sample forecasts** to see the offline examples after the PWA has been cached. Live forecasts and replay need internet access.

The Python model supports forecasts, replay, local ratings, and evaluation. Run its CLI from `sunset_model/` so the default database stays next to the model.

```sh
cd sunset_model
python sunset.py demo
python sunset.py predict patiala
python sunset.py replay patiala 2026-12-09 --lead 180
```

## Reading a forecast

Location suggestions appear after three characters. Choose **Save** to add a city or coordinates to **Favourites**. Choose **Saved** to remove it. Clearing site data also clears favourites.

The date buttons cover yesterday, today, and the next two days in IST. Choosing a sunset that has already passed opens its archived forecast. Use **Past dates** for older evenings. **Forecast details** shows the provider breakdown, GFS profile coverage and JSON download.

The summary explains whether to step outside, what could bring colour or block the light, and when to look. It accounts for missing data, stale forecasts and disagreement between models. Past forecasts describe what was predicted. The [Delhi](https://saanjh.aayushbindal.me/sunset-in-delhi.html), [Mumbai](https://saanjh.aayushbindal.me/sunset-in-mumbai.html) and [Bengaluru](https://saanjh.aayushbindal.me/sunset-in-bengaluru.html) links open the predictor for that city and fetch the next forecast when online. Visiting a city URL leaves your saved location unchanged.

The v0.5 score is a provisional 0–100 colour index. A clear horizon alone contributes up to 30 points. Higher scores need clouds that can catch low sunlight. Saanjh estimates the Sun’s angle at each cloud layer and checks whether other clouds or Earth’s shadow block the light. A high cloud can still glow when the solar disk is hidden. The weights need calibration against Indian observations.

Saanjh checks up to 16 points along three paths at three times around sunset. It uses GFS cloud cover at nine pressure levels where available and broad cloud layers elsewhere. If the models agree on a brighter side, Saanjh suggests where to look. A separate check flags forecasts that change category when distant clouds shift sideways by 25 km. Forecast details include v0.4 on the same weather inputs. [Model assumptions and research](sunset_model/README.md#what-changed)

## Learn from real sunsets

Rate an evening after sunset. You can keep the rating on your device or consent to sharing it privately with matching forecasts. Photo sharing needs separate consent. The standalone file saves locally. See the [ratings and privacy guide](api/README.md) for storage, retries and evaluation.

### Evaluate shared observations

Read the [server setup and daily report guide](api/README.md#evaluate-shared-observations) or [import consented observations](api/README.md#manual-observation-imports). Real observations, images and exports must stay outside Git.

## Verify changes

Run these commands from the repository root. The browser checks require Node.js 22 or newer and use mocked weather responses.

```sh
python -B -m unittest discover -s sunset_model
python -B sunset_model/check_scenarios.py
node check_history.mjs
node build_standalone.mjs --check
```

`check_history.mjs` covers browser and Python score parity, outing advice, guide links, provider errors, caching, samples, replay, local ratings, photo consent and retries, export, Python import and personal validation. Run `uv run --no-project --python 3.12 --with-requirements requirements.txt python -B -m unittest discover -s sunset_model` to include the JPEG tests with Pillow. After changing the PWA's HTML, assets, or modules, run `node build_standalone.mjs` to refresh the standalone page.

## Deployment

Vercel runs `node build_standalone.mjs` and publishes `lastlight/`. The build generates each city forecast from the same `index.html`, including the shared header, logo and controls. Generated city HTML is ignored by Git. The standalone file stays checked in. Vercel's local project association lives in the ignored `.vercel/` directory.

Keep city links and coordinates in the home page footer, location tips in `tools/city_pages.mjs` and URLs in [the sitemap](lastlight/sitemap.xml) and service worker. Use [Search Console](https://search.google.com/search-console/performance/search-analytics?resource_id=https%3A%2F%2Fsaanjh.aayushbindal.me%2F) to compare clicks and impressions for “sunset predictor” and city queries separately from searches for “Saanjh”.

## Weather data and observations

The live report shows the [CAMS aerosol optical depth at 550 nm](https://open-meteo.com/en/docs/air-quality-api) interpolated at sunset. This is a regional model estimate for the atmospheric column. A missing value triggers a fixed haze allowance and a shorter 15-minute cache lifetime before the next requested refresh. Check **Forecast details** for provider errors. Replays always use fixed haze because the archive workflow does not retrieve historical aerosol forecasts.

Live forecasts use ECMWF IFS, NOAA GFS and DWD ICON through Open-Meteo, with optional CAMS aerosol data. Replay uses historical forecast runs. Saanjh sends place searches and forecast coordinates to Open-Meteo and keeps its forecast cache in the browser. Use `local-data/` for copies of the ratings template, SQLite files, and forecast exports. [Weather API](https://open-meteo.com/en/docs) · [Geocoding API](https://open-meteo.com/en/docs/geocoding-api) · [Single Runs API](https://open-meteo.com/en/docs/single-runs-api) · [Provider terms](https://open-meteo.com/en/terms)
