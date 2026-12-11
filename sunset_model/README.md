# Sunset India 0.1

A local research model for the question “Is this sunset worth going out for?” It runs on Python 3.10+ using the standard library. Tested with Python 3.12 on Windows. No GPU, payment, trial, account, camera or OpenAI API required.

**Current state.** A hand-designed weather score is ready for experiments. The optional logistic model has no fitted Indian weights yet. Weather downloads could not be verified in the development environment because DNS failed. Tests use offline weather fixtures. No India-wide accuracy result is available.

## Start in PowerShell

Extract the ZIP, open the folder containing sunset.py and run these commands.

    python sunset.py demo
    python -m unittest -v
    python sunset.py geometry 2026-12-10

The demo runs offline. To fetch weather for the next sunset, use either a listed city or decimal latitude and longitude.

    python sunset.py predict patiala
    python sunset.py predict 27.553,76.635
    python sunset.py pilot
    python sunset.py status

The pilot requests the next sunset at each of 12 sites. It runs once when invoked. After sunset it targets the next day. Each site uses its own local sunset time. A cached forecast lasts up to three hours with a refresh available during the final hour. Repeated calls can receive the same upstream model run. No background service is installed.

A score of 70 is a relative colour index, not a 70% chance. The initial cutoffs of 36 and 65 are hypotheses. Large differences between the weather models trigger an explicit warning. If only one model is available, the program warns and uses it. Missing cloud layers cannot silently produce a clear-sky forecast.

## Collect observations

Rate what the sky looked like from roughly 15 minutes before to 25 minutes after sunset. Include ordinary and genuinely overcast days. Skip evenings you did not see or when buildings blocked your view. Do not rate whether the forecast was correct. Ideally rate before seeing the original prediction.

| Stars | Meaning |
|---|---|
| 1 | Dull or completely obscured by weather |
| 2 | Little colour |
| 3 | Pleasant but routine |
| 4 | Worth stepping out for |
| 5 | Exceptional |

Use the same site or coordinates as the prediction. The following illustrates syntax only. Substitute an evening you actually saw and your own rating.

    python sunset.py rate patiala 2026-12-09 4 --observer p01

Use a stable anonymous observer code. Ratings and weather stay in evenings.sqlite3 in the current folder. The optional --db path goes before the command. Never share a database containing personal coordinates without permission. Weather requests send coordinates and dates to Open-Meteo. Ratings and observer codes stay local.

For older observations, fill ratings.csv using one row per observer and evening. The template is intentionally empty. Use a site slug or a quoted coordinate pair in the first column, an IST date in YYYY-MM-DD, integer stars and an anonymous code. CSV rows must describe real observations. A gallery of only spectacular photos will bias the result. Duplicate identical imports are safe. Conflicts roll back the import.

    python sunset.py import-ratings ratings.csv
    python sunset.py backfill --lead 180 --limit 10
    python sunset.py status

Backfill only requests archived weather for rated evenings, in small batches. Repeat to continue. A single event can also be fetched with `python sunset.py replay patiala 2026-12-09 --lead 180`. Replay selects the latest six-hour cycle at least seven hours before the decision time. That lag is an assumption. Actual historical release times can differ. It skips GFS before 2 April 2026 and requires an IFS run from 14 March 2024 onward. Early IFS data can include hindcasts. No present-day haze estimate is inserted into an old forecast.

## Train and evaluate

Use a consistent lead. For a three-hour decision, collect a prediction between three and six hours before sunset. The latest eligible snapshot wins. A two-hour prediction cannot enter that evaluation. Use separate runs for 45, 180 and 360 minutes. The three-hour lookback means these experiments can overlap. Do not pool their sample counts.

    python sunset.py train --lead 180
    python sunset.py train --lead 180 --holdout kochi
    python sunset.py train --kind replay --lead 180 --export archive-v1.json
    python sunset.py train --lead 180 --export live-v1.json
    python sunset.py predict patiala --weights live-v1.json

The target is a majority of ratings at 4 or 5. Tied votes are excluded. Each coordinate and date counts once at a given lead. Use consistent reference coordinates for observers from the same site. Training requires multiple dates and both outcomes among the earlier dates. Unrated snapshots are excluded.

The last 20% of unique dates, rounded up, are reserved for evaluation. An optional named site is excluded from training on every date and tested on those later dates. The holdout matches that coordinate only. Neighbouring locations may share weather, so a regional study needs wider exclusions. Compare four scores on the exact same test events.

| Output | Question |
|---|---|
| overhead_only | How far can local cloud layers alone get us? |
| without_path | How does the baseline perform with local weather and haze alone? |
| prior | Does adding the sunward path help? |
| candidate | Does the learned correction improve the full baseline? |

Recall measures the share of worthwhile sunsets caught when recommending the highest-ranked third of evenings. Precision measures the share of those outings that were worthwhile. Ties receive proportional credit. Brier score measures squared error on the binary target, lower is better. The heuristic uses a provisional logistic mapping for this comparison. Treat small or single-class tests as diagnostics only.

The candidate adds an L2-regularised logistic correction to the fixed baseline logit. JSON contains the centering values, weights and held-out report. Export refits on all eligible dates except any excluded site. It never overwrites a file or replaces the baseline. Only explicitly supplied weights are used. Replay weights applied to live data omit aerosol information to match archive training and remain experimental. Avoid claiming improvement until later, geographically diverse live observations confirm it.

## What the score uses

- Solar time and azimuth use the [NOAA approximation](https://gml.noaa.gov/grad/solcalc/solareqns.PDF) and an unobstructed horizon. Hills, buildings, observer elevation and local shadows are excluded.
- The model samples the observer and points 25, 75 and 150 km toward sunset, including offshore grid cells. Cloud fractions are proxies for obstruction. The approach cannot directly measure cloud optical thickness or find every narrow gap. [NOAA's sunset explanation](https://www.atms.unca.edu/cgodfrey/cimms/html/metr2603/colors_sunset.htm) gives physical context.
- Each global weather model is scored separately. Mid and high clouds can catch colour. Low clouds along the path can block sunlight. Clear skies get a separate warm-horizon score. Rain, very high humidity and aerosol loading can reduce the score. Coefficients, distances and thresholds are hand-set. The model includes no US sunset ratings.
- The learned features include seasonal sine and cosine terms and model disagreement. There is no hard-coded national monsoon calendar. Indian regional skill must be measured using Indian observations across seasons.
- No image model is included. Photos can support later review with permission, but no prediction or photo can give itself a training label here.

## Verification and attribution

23 offline tests cover geometry, weather parsing, missing values, cache behaviour, archiving, labels, city and date splits, training and JSON export. The year sweep checks 4,380 city-days for plausible times and directions. Independent reference checks use rounded [Timeanddate city tables](https://www.timeanddate.com/sun/india/patiala?month=12&year=2026) for 10 December 2026. Maximum differences at the 12 sites were 78 seconds and 0.52 degrees. These are geometry checks only.

The offline demo uses local forecast cloud percentages and rain from MET Norway (CC BY 4.0) via Astronight for [New Delhi](https://astronight.app/stargazing-forecast/india/new-delhi) at 5 pm on 13 November 2026 and [Mumbai](https://astronight.app/stargazing-forecast/india/mumbai) at 6 pm on 10 November 2026, using the hours printed on the forecast tables. Relative humidity and distant clouds are hypothetical. The display is a sensitivity test, not a historical reconstruction. No demo data enters training.

Live forecasts are adapted from [Open-Meteo](https://open-meteo.com/en/docs), ECMWF IFS and NOAA GFS. [Aerosol optical depth](https://open-meteo.com/en/docs/air-quality-api) is from the Copernicus Atmosphere Monitoring Service (CAMS) via Open-Meteo. [Single Runs](https://open-meteo.com/en/docs/single-runs-api) supplies archive data. Retain attribution for modified data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The free endpoints are for [noncommercial use within provider limits](https://open-meteo.com/en/terms). Multi-location calls may count more than once. No paid fallback is configured.
