# Saanjh · Sunset forecasts for India

[Open Saanjh](https://saanjh.aayushbindal.me/) · [Project handoff](PROJECT_CONTEXT.md) · [Offline HTML](Lastlight-Forecast.html) · [Research](research/README.md) · [Release history](archive/README.md)

Saanjh estimates how much colour to expect at sunset and when to step outside. Search for an Indian city, PIN code or coordinates. The first visit starts in New Delhi. The browser remembers your last location and favourites.

## How Saanjh works today

Choose **Compare experimental v0.6** next to **Fetch forecast** to see two scores for the same location and date. You can also turn it on after loading a forecast. The standard v0.5 score still drives the advice, confidence, timing and rating history. Comparison works on live forecasts and replays with all 16 GFS cloud samples. With partial data the site explains why the second score is unavailable.

The [live forecast](https://saanjh.aayushbindal.me/) runs in the browser. Its colour index is a heuristic. A score of 70 does not imply a 70% chance of a beautiful sunset.

```mermaid
flowchart TD
    A[Location and local date] --> B[Calculate sunset time and direction]
    B --> C[Sample three paths towards the sun]
    C --> D[Open-Meteo cloud forecasts from GFS, ECMWF and ICON]
    C --> E[CAMS aerosol estimate or fallback with warning]
    D --> F[Browser evaluates light paths and model agreement]
    E --> F
    F --> G[Colour index, viewing window and outing advice]
    F --> H[Save live forecast snapshots on this device]
    D -->|Optional comparison| I[16 GFS cloud samples at sunset]
    I --> J[Adjusted v0.6 single-window score]
    J --> K[Compare alongside v0.5]
```

### What happens when someone rates a sunset?

```mermaid
flowchart TD
    A[After sunset on the selected date] --> B[Rate the evening]
    B -->|Standalone file| C[Save in the browser]
    B -->|Website| D[Read the sharing notice and submit]
    D --> E[Rating and any matching saved forecasts]
    D --> F[Resized photo only if attached]
    E --> G[Private storage via the Saanjh API]
    F --> G
    G --> H{Eligible forecast saved before sunset?}
    H -->|Yes| I[Compare forecast and rating by lead time]
    H -->|No| J[Count observation separately]
```

Submitting a rating does not automatically change the public model. The [evaluation guide](api/README.md#evaluate-shared-observations) explains matching, retries and privacy. The standalone HTML file saves ratings locally.

## Where the research stands

| Work | Result and decision |
|---|---|
| [v0.5](sunset_model/README.md) | Standard India forecast. Combines cloud geometry, light paths, model agreement, haze and timing. |
| [v0.6 weather](research/v0_6/README.md) | Two CatBoost variants trained on 1,791 Stanford city-days. The two-window version ranked activity better on the combined city and date test. Only the single-window version is offered as an optional comparison. |
| [High scores](research/v0_7/HIGH_SCORES.md) | The adjusted score reduces the gap between the forecast percentile and the underlying model index when the percentile is higher. It reduced false highs but missed more strong evenings. Keep advice on v0.5. |
| [Image judge](research/CAMERA_RESULTS.md) | Brown image preferences and camera checks help assess pictures. Composition, exposure and selection affect the result. |
| [v0.7 cameras](research/v0_7/README.md) | Steven Smethurst’s SkyPixel colour histories supported two experimental targets. The airport study found no clear gain over two-window v0.6. Both camera fits remain offline. |
| [Satellite study](research/sky_study/README.md) | Archived scans and camera comparisons remain separate from production. No IMD credentials or private feeds in the browser. |

The browser comparison uses a sunset snapshot in place of a six-hour training average. It estimates a signal learned from US posting activity. A high value cannot establish how much people in India will enjoy that sunset. The [full-season study](research/v0_7/HIGH_SCORES.md#full-season-camera-check) found little change in average error across 2,078 camera evenings. Those results concern camera colour.

**Next milestones.** Record predictions before sunset on consecutive Indian dates, including ordinary evenings. Compare saved forecasts with opted-in ratings across lead times. Keep whole locations and later dates out of fitting. Track false alarms alongside missed worthwhile evenings and check whether a change holds across seasons. Review any change to the default separately. See the [research checkpoints](research/PROGRESS.md).

## How the proposed forecasting system would work

**Satellite research.** This experiment asks whether satellite observations available 45 minutes before sunset can improve the recommendation to step outside. The two branches meet only after predictions have been saved.

```mermaid
flowchart TD
    subgraph Forecast[Before sunset]
        A[Satellite scans available by the cutoff] --> B[Estimate cloud height, movement and illumination]
        B --> C[Satellite-only candidate]
        D[Weather forecasts available by the cutoff] --> E[Current model and weather baselines]
        C --> F[Freeze predictions, versions and input times]
        E --> F
    end
    subgraph Outcomes[After sunset]
        G[Camera sequences] --> H[Estimate colour change and peak time]
        I[Blind human reviews and local outing ratings] --> J[Keep photo appeal and outing verdicts separate]
    end
    F --> K[Match by place, evening and forecast lead]
    H --> K
    J --> K
    K --> L[Evaluate on later dates and held-out regions]
    L --> M{More worthwhile trips without more missed sunsets?}
    M -->|Evidence sufficient| N[Review for a staged release]
    M -->|Uncertain or worse| O[Keep current model and investigate misses]
```

### What counts as a good sunset?

| Evidence | What it measures | How to use it |
| --- | --- | --- |
| [Brown Transient Attributes](https://jrenzhile.com/publications/siggraph2014/TransientAttributes.pdf) | Human judgements of whole-scene beauty and a combined sunrise/sunset attribute | Test the [image judge](research/CAMERA_RESULTS.md) on unseen cameras |
| [Stanford sunset study](https://cs.stanford.edu/~emmap1/sunset_paper.pdf) | Posting activity by city and day, validated with human comparisons | Compare [weather rankings](research/v0_6/README.md) against an indirect measure of interest |
| [SkyPixel](https://github.com/funvill/skypixel/tree/main/images) | Average colour of a camera crop over time | Use original observations only. Exclude weather-based gap fills and verify camera clocks and views |
| [Project Sunset](https://github.com/funvill/project-sunshine/blob/main/reports/days.json) | A camera algorithm's estimate of bright, warm sky | Check colour and timing against independently reviewed clips |
| Consented local ratings | Whether people found the evening worth watching | Evaluate outing advice, including ordinary evenings and missed opportunities |

### Where IMD station data could help

Historical station observations can help explain why a prediction failed. The proposed offline workflow needs no IMD connection in the website. Confirm permitted uses under the [IMD undertaking](https://dsp.imdpune.gov.in/home_certificateformats.php) before using restricted data.

```mermaid
flowchart LR
    A[Approved IMD historical observations] --> B[Private offline comparison]
    C[Archived forecast for the station and time] --> B
    B --> D[Check errors in visibility, haze and cloud layers]
    D --> E[Investigate alongside local sunset ratings]
    E --> F[Test improvements using inputs available at forecast time]
```

Record the station distance and observation time. A measurement taken after the decision can explain a miss but cannot be an input to that forecast. Keep restricted records and credentials outside Git, public assets and browser responses. Check permission separately for training, public deployment and publication of derived results.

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

The date buttons cover yesterday, today, and the next two days in IST. Choosing a sunset that has already passed opens its archived forecast. Use **Past dates** for older evenings. **Forecast details** explains which clouds might light up or block the view and why the forecast has its confidence level. Select **Compare with v0.6** there to read both interpretations. **Weather data and model checks** holds the provider scores, haze reading, cloud profiles, older scores and JSON download.

The experimental sky description uses simple rules to describe the same GFS cloud layers that v0.6 receives. It illustrates a possible view. The learned model ranks cloud patterns and cannot predict an exact hue or identify which feature caused a particular score.

The summary explains whether to step outside, what could bring colour or block the light, and when to look. It accounts for missing data, stale forecasts and disagreement between models. Past forecasts describe what was predicted. The [Delhi](https://saanjh.aayushbindal.me/sunset-in-delhi.html), [Mumbai](https://saanjh.aayushbindal.me/sunset-in-mumbai.html) and [Bengaluru](https://saanjh.aayushbindal.me/sunset-in-bengaluru.html) links open the predictor for that city and fetch the next forecast when online. Visiting a city URL leaves your saved location unchanged.

The v0.5 score is a provisional 0–100 colour index. A clear horizon alone contributes up to 30 points. Higher scores need clouds that can catch low sunlight. Saanjh estimates the Sun’s angle at each cloud layer and checks whether other clouds or Earth’s shadow block the light. A high cloud can still glow when the solar disk is hidden. The weights need calibration against Indian observations.

Saanjh checks up to 16 points along three paths at three times around sunset. It uses GFS cloud cover at nine pressure levels where available and broad cloud layers elsewhere. If the models agree on a brighter side, Saanjh suggests where to look. A separate check flags forecasts that change category when distant clouds shift sideways by 25 km. Forecast details include v0.4 on the same weather inputs. [Model assumptions and research](sunset_model/README.md#what-changed)

## Learn from real sunsets

After sunset, choose one to five stars and press **Submit rating**. The notice by the button explains what you agree to share privately with Saanjh. Open **Add a photo or sky details** for optional fields. Attaching an image changes the button to **Submit rating and photo**. The standalone file saves locally. See the [ratings and privacy guide](api/README.md) for storage, retries and evaluation.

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

**Use my current location** requests a single position only when pressed. Saanjh rounds it to three decimal places before sending it to Photon for an area name. The named point is remembered in the browser and used for forecasts. If lookup fails, the previous selection stays in place.

Live forecasts use ECMWF IFS, NOAA GFS and DWD ICON through Open-Meteo, with optional CAMS aerosol data. Replay uses historical forecast runs. Saanjh sends Indian place names and PIN codes to Photon (OpenStreetMap) and forecast coordinates to Open-Meteo. It accepts coordinates directly and keeps its forecast cache in the browser. Use `local-data/` for copies of the ratings template, SQLite files, and forecast exports. [Weather API](https://open-meteo.com/en/docs) · [Photon search and usage limits](https://github.com/komoot/photon#demo-server) · [Single Runs API](https://open-meteo.com/en/docs/single-runs-api) · [Provider terms](https://open-meteo.com/en/terms)
