# Saanjh

Saanjh (साँझ) forecasts sunset colour across India. It remembers your last selected location in your browser and starts with New Delhi on your first visit. Search for an Indian city or PIN code, or enter decimal latitude and longitude. Choose a location and fetch a forecast, replay a past date using archived forecasts, or try three built-in samples. The illustration responds to the forecast score. The forecast details show the weather-model breakdown, GFS profile coverage, comparisons with previous scores, and a JSON download.

Location suggestions appear after three characters. Choose **Save** beside the current location to add a city or coordinates to **Favourites** in this browser. Select a favourite to return to it without searching. Choose **Saved** to remove the selected location. Clearing site data also clears favourites.

The date buttons cover yesterday, today, and the next two days in IST. Choosing a sunset that has already passed opens its archived forecast. Use **Past dates** for older evenings.

[Open Saanjh](https://lastlight.aayushbindal.me/)

The v0.4 score is a provisional 0–100 colour index. It checks 16 points along three paths. If the models agree on a brighter side, Saanjh suggests where to look. A separate check flags forecasts that change category when distant clouds shift sideways by 25 km. It uses GFS cloud cover at nine pressure levels to estimate which clouds catch or block sunlight across three twilight phases. Where profiles are unavailable it uses broad cloud layers and fixed heights. It has yet to be calibrated against Indian field observations. [Python model notes](sunset_model/README.md) · [Field-study roadmap](Lastlight-Model-Roadmap.md)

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

## Learn from real sunsets

Fetch a live forecast before sunset. From 15 minutes after sunset, the page asks how the sky looked at the selected location. The prompt stays available until the next evening's prompt opens. It works while the page is open or when you return. No push notifications are sent.

Rate ordinary and cloudy evenings too. Choose **Missed it or view blocked** if you could not see the sky. A 4 or 5 means the evening was worth going out for. Glowing clouds and a warm horizon are recorded separately. An optional JPEG, PNG or WebP contributes the fraction of warm pixels and average saturation from the upper three quarters of the frame. Camera settings, buildings and filters can distort these values. Only the human rating supplies the training label.

The browser keeps up to four live forecasts per location and date, covering the latest forecast and the last available before 45, 180 and 360 minutes to sunset. Old unrated snapshots are pruned as new forecasts are saved. Clearing site storage removes local observations. Downloads contain coordinates and timestamps. Photos and their metadata are never uploaded or saved by Saanjh.

The **experimental personal outlook** uses only earlier ratings for this location, version and similar forecast lead (up to 90 minutes, over 90 minutes through 6 hours, or over 6 through 12 hours). Similar scores carry more weight. The correction starts conservatively with 12 neutral observations. After 20 eligible evenings, each subsequent prediction is checked using only ratings already available when it was fetched. The outlook appears only after at least 15 such checks with at least three examples of each outcome and a lower mean squared probability error (Brier score) than the provisional baseline. This is a screening rule. The public colour index stays unchanged.

### Evaluate shared observations

There is no central collector. With permission, use **Download observations for this location** and keep each JSON in the ignored `local-data/` folder. Use a consistent anonymous observer code per contributor. From the repository root, substitute the downloaded filename and observer code below.

```sh
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 import-feedback local-data/observations.json --observer OBSERVER_CODE
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 status
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 audit --kind live --lead 180
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 train --kind live --lead 180 --export local-data/candidate.json
```

Repeat imports are safe. Conflicting votes for the same observer and evening stop the import for review. The importer checks weather ranges, geometry, forecast times and score consistency. It cannot authenticate a user's clock or verify the view. Ratings without a saved live forecast are available for separate archive studies. Photo summaries and sky descriptions stay out of the weather features.

Start with forecasts fetched three to six hours before sunset. Repeat separately for 45 and 360 minutes. The audit compares the same rated evenings with and without ICON, with and without side views, and with CAMS or fixed haze. Inspect the matched subset with both ICON and side data and compare errors on evenings flagged as sensitive to cloud position. Train fits a candidate on earlier dates and tests on the latest 20% of dates. Use `--holdout kochi` to test transfer once there are enough ratings there. Compare against the training frequency and v0.4 using lower Brier error and higher precision and recall at the same number of outings. Freeze a candidate and confirm gains on new evenings across regions and seasons before changing the public model. See the [model guide](sunset_model/README.md) for using candidate weights.

## Verify changes

Run these commands from the repository root. The browser checks require Node.js 22 or newer and use mocked weather responses.

```sh
python -B -m unittest discover -s sunset_model
python -B sunset_model/check_scenarios.py
node check_history.mjs
node build_standalone.mjs --check
```

`check_history.mjs` covers browser and Python score parity, provider errors, caching, samples, replay, local ratings, photo summaries, export, Python import and personal validation. After changing the PWA's HTML, assets, or modules, run `node build_standalone.mjs` to refresh the standalone page.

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

The live report shows the [CAMS aerosol optical depth at 550 nm](https://open-meteo.com/en/docs/air-quality-api) interpolated at sunset. This is a regional model estimate for the atmospheric column. A missing value triggers a fixed haze allowance and a shorter 15-minute cache lifetime before the next requested refresh. Check **Forecast details** for provider errors. Replays always use fixed haze because the archive workflow does not retrieve historical aerosol forecasts.

Live forecasts use ECMWF IFS, NOAA GFS and DWD ICON through Open-Meteo, with optional CAMS aerosol data. Replay uses historical forecast runs. Saanjh sends place searches and forecast coordinates to Open-Meteo and keeps its forecast cache in the browser. Use `local-data/` for copies of the ratings template, SQLite files, and forecast exports. [Weather API](https://open-meteo.com/en/docs) · [Geocoding API](https://open-meteo.com/en/docs/geocoding-api) · [Single Runs API](https://open-meteo.com/en/docs/single-runs-api) · [Provider terms](https://open-meteo.com/en/terms)
