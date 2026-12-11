# Lastlight

Lastlight forecasts sunset colour across India. It remembers your last selected location in your browser and starts with New Delhi on your first visit. Search for an Indian city or PIN code, or enter decimal latitude and longitude. Choose a location and fetch a forecast, replay a past date using archived forecasts, or try three built-in samples. The illustration responds to the forecast score. The forecast details show the weather-model breakdown, the v0.1 comparison, and a JSON download.

Location suggestions appear after three characters. The date buttons cover yesterday, today, and the next two days in IST. Choosing a sunset that has already passed opens its archived forecast. Use **Past dates** for older evenings.

[Open Lastlight](https://lastlight.aayushbindal.me/)

The v0.2 score is a provisional 0–100 colour index. It combines cloud cover along the sunward path with weather around three twilight phases. It has yet to be calibrated against Indian field observations. [Python model notes](sunset_model/README.md) · [Field-study roadmap](Lastlight-Model-Roadmap.md)

## Run locally

Open [Lastlight-Forecast.html](Lastlight-Forecast.html) directly in a browser for the self-contained version. For the installable progressive web app (PWA), run this from the repository root with Python 3.10 or newer.

```sh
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

## Verify changes

Run these commands from the repository root. The browser checks require Node.js 22 or newer and use mocked weather responses.

```sh
python -B -m unittest discover -s sunset_model
python -B sunset_model/check_scenarios.py
node check_history.mjs
node build_standalone.mjs --check
```

`check_history.mjs` covers browser and Python score parity, provider errors, forecast caching, samples, and past-date replay. After changing the PWA's HTML, assets, or modules, run `node build_standalone.mjs` to refresh the standalone page.

## Deployment

The production PWA is hosted on Vercel. Its [vercel.json](vercel.json) publishes `lastlight/` from the repository root with no build dependencies. The standalone HTML can also be served independently as `index.html`. Vercel's local project association lives in the ignored `.vercel/` directory.

## History

The first three commits reconstruct the release sequence from the supplied folder snapshots. The tags mark those imports.

| Tag | Release |
| --- | --- |
| `v0.1` | Sunset India Python model with live and archived weather, ratings, and evaluation |
| `v0.2-preview` | Three-phase twilight scoring and the sample-only Lastlight PWA |
| `v0.2-connected` | Live and replay forecasts in the PWA and standalone page, JSON export, and Vercel configuration |

## Weather data and observations

Live forecasts use ECMWF IFS and NOAA GFS through Open-Meteo, with optional CAMS aerosol data. Replay uses historical forecast runs. Lastlight sends place searches and forecast coordinates to Open-Meteo and keeps its forecast cache in the browser. Use `local-data/` for copies of the ratings template, SQLite files, and forecast exports. [Weather API](https://open-meteo.com/en/docs) · [Geocoding API](https://open-meteo.com/en/docs/geocoding-api) · [Single Runs API](https://open-meteo.com/en/docs/single-runs-api) · [Provider terms](https://open-meteo.com/en/terms)
