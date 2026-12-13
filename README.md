# Saanjh

Saanjh (साँझ) forecasts sunset colour across India. It remembers your last selected location in your browser and starts with New Delhi on your first visit. Search for an Indian city or PIN code, or enter decimal latitude and longitude. Choose a location and fetch a forecast, replay a past date using archived forecasts, or try three built-in samples. The illustration responds to the forecast score. The forecast details show the weather-model breakdown, GFS profile coverage, comparisons with previous scores, and a JSON download.

Location suggestions appear after three characters. Choose **Save** beside the current location to add a city or coordinates to **Favourites** in this browser. Select a favourite to return to it without searching. Choose **Saved** to remove the selected location. Clearing site data also clears favourites.

The date buttons cover yesterday, today, and the next two days in IST. Choosing a sunset that has already passed opens its archived forecast. Use **Past dates** for older evenings.

[Open Saanjh](https://saanjh.aayushbindal.me/)

Website release v0.5.1 keeps the v0.5 colour index. The summary explains whether to step outside, what could bring colour or block the light, and when to look. It accounts for missing data, stale forecasts and disagreement between models. Past forecasts describe what was predicted. The [Delhi](https://saanjh.aayushbindal.me/sunset-in-delhi.html), [Mumbai](https://saanjh.aayushbindal.me/sunset-in-mumbai.html) and [Bengaluru](https://saanjh.aayushbindal.me/sunset-in-bengaluru.html) links open the predictor for that city and fetch the next forecast when online. Visiting a city URL leaves your saved location unchanged.

The v0.5 score is a provisional 0–100 colour index. A clear horizon alone contributes up to 30 points. Higher scores need clouds that can catch low sunlight. Saanjh estimates the Sun’s angle at each cloud layer and checks whether other clouds or Earth’s shadow block the light. A high cloud can still glow when the solar disk is hidden. The weights need calibration against Indian observations.

Saanjh checks up to 16 points along three paths at three times around sunset. It uses GFS cloud cover at nine pressure levels where available and broad cloud layers elsewhere. If the models agree on a brighter side, Saanjh suggests where to look. A separate check flags forecasts that change category when distant clouds shift sideways by 25 km. Forecast details include v0.4 on the same weather inputs. [Model assumptions and research](sunset_model/README.md#what-changed) · [Field-study roadmap](Lastlight-Model-Roadmap.md)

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

## Learn from real sunsets

Choose an evening to rate the sunset for that date and location. The form opens when sunset has passed and is available for dates you revisit. Fetch a live forecast before sunset if you want to pair it with your rating.

Rate ordinary and cloudy evenings too. Choose **Missed it or view blocked** if you could not see the sky. A 4 or 5 means the evening was worth going out for. Glowing clouds and a warm horizon are recorded separately. An optional JPEG, PNG or WebP contributes the fraction of warm pixels and average saturation from the upper three quarters of the frame. Camera settings, buildings and filters can distort these values. Only the human rating supplies the training label.

The browser keeps up to four live forecasts per location and date, covering the latest forecast and the last available before 45, 180 and 360 minutes to sunset. Old unrated snapshots are pruned as new forecasts are saved. Clearing site storage removes local observations. Downloads contain coordinates, timestamps and any colour measurements. Local storage and downloads exclude image files.

The **experimental personal outlook** uses only earlier ratings for this location, version and similar forecast lead (up to 90 minutes, over 90 minutes through 6 hours, or over 6 through 12 hours). Similar scores carry more weight. The correction starts conservatively with 12 neutral observations. After 20 eligible evenings, each subsequent prediction is checked using only ratings already available when it was fetched. The outlook appears only after at least 15 such checks with at least three examples of each outcome and a lower mean squared probability error (Brier score) than the provisional baseline. This is a screening rule. The public colour index stays unchanged.

### Evaluate shared observations

On the HTTPS deployment, check **I agree to send this rating to Saanjh** before choosing **Submit rating**. The box starts unchecked. Submission keeps a local copy and sends that evening’s rating, sky answers, exact coordinates, timestamps and up to four matching v0.4 or v0.5 live forecasts to private storage. The form confirms receipt only after the server responds. Retry an unconfirmed upload using the same observation. **Save on this device only** and skipping send nothing. A saved local rating can be submitted later with consent. The local standalone file saves only on that device.

Ratings without an eligible forecast are welcome. The report counts them under `ratings_without_forecast` and excludes them from model comparisons, even if another visitor saved a forecast at the same coordinates. Only ratings paired with a live forecast include a cloud comparison. Colour measurements, favourites and other evenings stay local. Sharing an edit requires fresh consent. The latest shared revision counts once per browser and evening. Clearing browser storage also clears the private retry identifier.

To contribute an image, select your own sky photo and separately check **Also share a private copy of this sky photo** before saving. Both sharing options start off. The browser sends a JPEG up to 1024 pixels on its longest side. The server checks its dimensions and rebuilds it from pixels to remove metadata. The image is linked to the observation by identifier and revision under `photos/v1/` in the private store. Exact coordinates remain in the paired forecast. Avoid faces and identifying details. Failed photo uploads can be retried while the resized copy is in memory. After reloading, select the photo again and opt in again. Editing a rating or clearing browser storage does not delete earlier contributions. The daily evaluation reads ratings and forecasts only. Photos are for private review and do not change live scores.

The write-only Python function at `/api/ratings` validates the observation and recomputes the forecast before writing it to a private Vercel Blob store. Connect a private store to production with `BLOB_READ_WRITE_TOKEN` and set a random `CRON_SECRET` for Vercel Cron. The daily job at 19:00 UTC writes a location-free report under `reports/<version>/<IST-date>.json` in the private store. Older shared revisions stay in private storage. The reports and contributions are accessible to store administrators. Browser-provided weather and ratings are self-reported, and repeated submissions from different browsers are possible.

To compute the report on demand from the linked repository, use the Vercel CLI and uv with Python 3.12.

```sh
vercel env run -e production -- uv run --no-project --python 3.12 --with-requirements requirements.txt python -B sunset_model/community.py
```

Each location and date gets one majority vote. Ties are excluded. The report uses the latest eligible forecast and separate 45, 180 and 360 minute lead windows. It compares v0.4 and v0.5 on identical pre-sunset weather. The `saved_v05` section isolates forecasts originally issued by v0.5. The `rescored_v04` count identifies retrospective comparisons. A candidate learns from earlier dates and is evaluated on the most recent 20% of dates. Positive Brier reductions indicate lower squared probability error on that sample, using provisional mappings from colour scores to probabilities. Check sample counts, class balance, precision and recall before drawing conclusions. A retrospective split can include ratings submitted after the sunset being scored. Verify any improvement prospectively before releasing new weights. Public scores change only through a reviewed model release.

### Manual observation imports

With permission, use **Download observations for this location** and keep each JSON in the ignored `local-data/` folder. Use a consistent anonymous observer code per contributor. From the repository root, substitute the downloaded filename and observer code below.

```sh
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 import-feedback local-data/observations.json --observer OBSERVER_CODE
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 status
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 audit --kind live --lead 180
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 train --kind live --lead 180 --export local-data/candidate.json
```

Repeat imports are safe. Conflicting votes for the same observer and evening stop the import for review. The importer checks weather ranges, geometry, forecast times and score consistency. It cannot authenticate a user's clock or verify the view. Ratings without a saved live forecast are available for separate archive studies. Photo summaries and sky descriptions stay out of the weather features.

Start with forecasts fetched three to six hours before sunset. Repeat separately for 45 and 360 minutes. The audit compares the same rated evenings with and without ICON, with and without side views, and with CAMS or fixed haze. Inspect the matched subset with both ICON and side data and compare errors on evenings flagged as sensitive to cloud position. Train fits a candidate on earlier dates and tests on the latest 20% of dates. Use `--holdout kochi` to test transfer once there are enough ratings there. Compare against the training frequency and v0.5 using lower Brier error and higher precision and recall at the same number of outings. Freeze a candidate and confirm gains on new evenings across regions and seasons before changing the public model. See the [model guide](sunset_model/README.md) for using candidate weights.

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

Keep city links and coordinates in the home page footer, location tips in `city_pages.mjs` and URLs in [the sitemap](lastlight/sitemap.xml) and service worker. Use [Search Console](https://search.google.com/search-console/performance/search-analytics?resource_id=https%3A%2F%2Fsaanjh.aayushbindal.me%2F) to compare clicks and impressions for “sunset predictor” and city queries separately from searches for “Saanjh”.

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
