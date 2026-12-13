# Sunset India 0.5

A local research model for the question “Is this sunset worth going out for?” It runs on Python 3.10+ using the standard library. Tested with Python 3.12 on Windows. No GPU, payment, trial, account, camera or OpenAI API required.

The hand-designed weather score is ready for experiments. The optional logistic model has no published fitted Indian weights yet. Tests use offline weather fixtures. No India-wide accuracy result is available. See [browser feedback and evaluation](../README.md#learn-from-real-sunsets) to import shared observations and compare CAMS with fixed haze.

## Benchmark the forecast

Use a local database with [consented observations](../README.md#evaluate-shared-observations). From the repository root, run a separate report for each decision time (45, 180 or 360 minutes before sunset). The command reads saved forecasts and makes no network requests. Choose a new filename for each private HTML report.

```sh
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 benchmark --kind live --lead 180 --html local-data/live-180.html
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 benchmark --kind replay --lead 180 --html local-data/replay-180.html
```

The JSON summary omits dates and sites. The optional HTML and `--details` output contain private locations and dates. Each location and date counts once at the chosen lead. Tied human votes are omitted. A majority of 4–5 stars means worthwhile. An evening without an eligible forecast is absent. Replays use archived model runs and fixed haze. Keep them separate from live forecasts and never pool leads as independent evenings.

The first table compares v0.4, v0.5 and v0.5 computed separately with IFS, GFS or ICON on the same evenings with all three providers and three phases. The JSON field `all_v05` also includes evenings with partial coverage. Below 36 on a worthwhile evening is a miss. At least 65 on an ordinary evening is a false alarm. The middle band represents an uncertain outing. These are score bands, not the exact wording of the advice. Ranking AUC gives half credit for ties and stays undefined if either outcome is absent.

One diagnostic counts how often the providers differ by at least 25 percentage points in low, middle or high cloud cover overhead at sunset when v0.5 scores below 36. Check both good and ordinary evenings caught by the flag. The threshold is exploratory. Collect ordinary, dull and beautiful days on a regular schedule. Use selected historical misses for debugging. Freeze a proposed change before evaluating it on later live evenings and held-out locations with the existing equal-outing-budget audit.

## External research

The [Stanford and Brown benchmark](EXTERNAL_BENCHMARK.md) tests scoring assumptions with independent US social activity and same-camera scene labels. It runs separately from the Indian live and replay reports. No external labels are imported into the training database.

## Inspect clouds and rated photographs

Run these optional research commands from the repository root. Install Pillow in your Python environment for reading pixels. The regular forecast and HTML review use the standard library.

```sh
python -m pip install Pillow
python -B sunset_model/satellite.py new-delhi 2025-07-15 local-data/delhi-2025-07-15
```

The satellite tool saves the [NASA GIBS](https://gibs.earthdata.nasa.gov/layer-metadata/v1.0/) Aqua MODIS daytime image, two cloud maps, the original colour scales and a report in a new folder. The six sample locations follow the forecast bearing. Cloud-top height is in metres. Optical thickness describes attenuation of light and is dimensionless. Physical depth in metres also requires cloud-base information. Each interval describes a map colour bin. A missing retrieval can mean clear sky, absent coverage or a failed retrieval. The daily mosaic lacks the precise observation and publication times needed to use it for a live forecast. Keep it for investigating past errors. [Height scale](https://gibs.earthdata.nasa.gov/colormaps/v1.3/MODIS_VIIRS_Cloud_Top_Height.xml) · [Optical thickness scale](https://gibs.earthdata.nasa.gov/colormaps/v1.3/MODIS_VIIRS_Cloud_Optical_Thickness.xml)

For a geostationary experiment over India, request INSAT-3DS cloud top properties (`3SIMG_L2B_CTP`) and daytime cloud microphysics (`3SIMG_L2C_CMP`) through an approved MOSDAC account. Check the HDF fields, quality flags, coverage, acquisition and arrival times before pairing a frame to a decision. The archive and product credentials belong on a collector outside the public PWA. [Product catalogue](https://mosdac.gov.in/docs/INSAT-3DS_Operational_Products_V1.pdf) · [Download API](https://www.mosdac.gov.in/downloadapi-manual)

### Build and review a reference pool

Use the [AVA archive](https://huggingface.co/datasets/TPagent/AVA), [AVA vote file](https://github.com/ylogx/aesthetics/tree/master/data/ava) and the public titles from [DPChallenge 959](https://www.dpchallenge.com/challenge_results.php?CHALLENGE_ID=959). The titles file is a local JSON object keyed by image ID with a title string as each value. The first command accepts the full AVA vote file or its challenge 959 rows. If the reference CSV already exists, start with the second command.

```sh
python -B sunset_model/photo_references.py local-data/ava959.txt local-data/ava959_titles.json local-data/AVA_dataset.zip local-data/sunset-references.csv
python -B sunset_model/sunset.py --db :memory: review-photos local-data/sunset-references.csv local-data/references.html
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 review-photos local-data/sunset-references.csv local-data/observations.html --lead 180
```

The reference pool uses titles to select likely evening scenes from a mixed sunrise and sunset challenge. It retains all qualifying ratings with at least 50 votes. Photos stay with their photographers. The CSV stores IDs, links, vote counts, weighted mean ratings and two colour measurements. These approximate the browser's warm-pixel fraction and saturation. The report tests the average rating of five similar photos against the overall average, leaving out the target each time. Whole-photo ratings can reflect composition, editing and foreground subjects. Competition entries may underrepresent grey skies.

After [importing consented observations](../README.md#evaluate-shared-observations), the third command pairs the original live forecast and local majority rating with three visual references selected by colour. Multiple photos for a site and day contribute their median measurements. Keep reports private because they include coordinates and dates. Use a fresh output filename each time.

The existing training command learns score corrections from pre-sunset weather and local human verdicts, including evenings without photos. The photo pool helps review misses after sunset. Its scores never become Indian outing labels. Keep the candidate experimental until it improves results on later dates and held-out cities.

## Upgrading and checking 9 December

Keep your existing evenings.sqlite3 and CSV files private. Browser imports verify the original score for each release from v0.2 through v0.5. The audit can re-score v0.4 weather in memory without changing the saved forecast. Older versions lack the wider grid. Old JSON weights are incompatible. Refit local candidates using v0.5 observations.

    python sunset.py replay patiala 2026-12-09 --lead 180
    python sunset.py demo
    python check_scenarios.py
    python sunset.py audit --kind replay --lead 180

Replay prints the indices computed on the same archived cycle. The first command needs internet. Demo and the 384-case scenario sweep are offline. Audit needs rated evenings and no ML fitting. It skips incomplete weather windows, counts worthwhile sunsets scoring below 36 and ordinary sunsets scoring 65 or above, and compares recall at the same outing budget. These counts use numeric thresholds even if the text warns about uncertainty. Test future evenings too.

## What changed

**Version 0.5** separates a warm horizon from cloud colour. When the Sun is low, a cloud base can light up while the ground is in shadow. Its height, the Sun’s angle and clouds along the ray all matter. See the [WMO International Cloud Atlas](https://cloudatlas.wmo.int/en/appearance-of-clouds-colour.html) and [Simulating colors of clear and partly cloudy skies](https://doi.org/10.1364/AO.44.005723). These sources motivate the geometry. The following scoring choices are provisional and require field tests.

- For each cloud height, shift solar elevation by the sunward distance divided by Earth’s radius in radians. Keep the existing shadow and obstruction tests. For a sun above the cloud’s local horizontal, gradually reduce the light factor to 55% over one horizon dip at that height, allowing for illuminated edges. This approximates how the underside becomes exposed as the sun drops. We do not measure the slope of individual clouds.
- Within each layer, count the lowest occupied pressure level first. A higher level contributes only the extra area beyond the maximum cover below it. This assumes maximum overlap within a layer. When levels are unavailable, use 1 and 2 km for low clouds, 4 and 6 km for middle clouds and 9 and 11 km for high clouds.
- Scale each layer’s light by the square root of its cover and a weight of 0.65, 0.93 or 1 from low to high. Low cloud limits visibility and middle cloud reduces the visible high layer. Combine the three signals with diminishing returns, using one minus the product of the remaining fractions. Compare overhead and nearby clouds within each view.
- A clear horizon contributes up to 30 points, scaled by the open light path and local visibility. Cloud glow fills a fraction of the remaining visible range. A completely clear sky can still be beautiful. This heuristic prioritises lit clouds and may underrate vivid clear evenings or overrate thick cloud decks.

**Comparing releases.** The audit runs v0.4 and v0.5 on the same weather and reports false positives, missed good evenings, Brier score, precision and recall. The `saved_v05` subset excludes retrospective v0.4 inputs. With ICON alone, the v0.4 and v0.5 comparison remains possible. Use `with_ecmwf_or_gfs` when the overall sample includes some ICON-only evenings and earlier scores need a matched subset.

Version 0.4 adds [DWD ICON Global](https://open-meteo.com/en/docs/dwd-api) alongside ECMWF IFS and NOAA GFS. For each model we batch the observer and five distances (25, 75, 150, 250 and 350 km) along each of three paths. The two side paths run approximately parallel, offset 25 km to the left and right. The nearest side clouds are about 45° away from the sunset bearing. Sunlight still comes from the sunset direction. All views share the local weather, overhead illumination and central horizon. Each phase weights the central view 50% and each side 25%. If a side is missing the phase falls back to the central view. When the archive requires individual point requests we limit them to the central path.

A viewing suggestion needs at least two models and a majority of available models. Each vote requires all three views at all three times. The winning side must average at least 0.42 on the raw illumination scale, leading both other views by at least 0.10. These cutoffs are provisional.

**Cloud position test.** To see how much the result depends on where the weather model places a cloud bank, we hold the observer and aerosol forecast fixed and substitute each entire side path for the central one. We compare three central-only scores, including the unshifted case. A warning requires a range of at least 10 points crossing 36 or 65. This is a sensitivity test. It gives neither a confidence interval nor a probability. It runs only with complete data and never changes the score. The idea comes from [spatial verification of solar forecasts](https://www.sciencedirect.com/science/article/pii/S1364032124003812). The specific distances, thresholds and weights need local testing. [Research on twilight colours](https://journals.ametsoc.org/abstract/journals/apme/65/5/JAMC-D-25-0206.1.xml) also motivates distinguishing glowing clouds from clear-horizon colour when recording outcomes.

**Testing on real evenings.** In the audit, compare `v03` (original sources) with `centre` (includes ICON), then `centre` with `v04` (adds the side views). Use `icon_and_side_views` to restrict this comparison to complete inputs. `cloud_position` separates sensitive and stable cases to check whether the warning detects more errors. Compare matched evenings at the same lead, especially through changes in season. A forecast based on ICON alone has no v0.3 counterpart.

Since v0.3 the model requests [GFS cloud fractions and geopotential heights](https://open-meteo.com/en/docs/gfs-api) at 925, 850, 700, 600, 500, 400, 300, 250 and 200 hPa. Heights are relative to local ground. The layer boundaries are 3 and 8 km over the observer and 25 km sunward. Where two levels bracket the light ray, obstruction blends the interpolated estimate and broad cloud layers equally.

The model traces straight rays on a spherical Earth out to 350 km. A ray passing through Earth gets no direct light. It adjusts for differences in ground elevation between profiled points. It cannot resolve ridgelines or measure satellite cloud tops or optical thickness. All phases use the sunset bearing and a local approximation to the Sun's rotation.

The three phases are 15 minutes before, at sunset and 10 minutes after. Weather between hourly values is interpolated. Each phase samples the same forecast. The phase mean gets 60% weight and the best phase gets 40%. Version 0.5 retires the 35% v0.1 blend that could penalise a lit cloud twice. A large disagreement with v0.1 still triggers a warning. Missing phases are left out. With only four samples, v0.5 checks sunset alone on the shorter path and warns about the missing data.

The offline demo holds the local weather constant across phases. The scenario sweep spans 12 sites on four dates with eight artificial cloud arrangements each. It checks for modelling mistakes, not accuracy. No trial, paid endpoint or generated training label is used.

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

The pilot requests the next sunset at each of 12 sites. It runs once when invoked. After sunset it targets the next day. Each site uses its own local sunset time. A cached forecast lasts up to three hours with a refresh available during the final hour. Missing aerosol data shortens the cache lifetime to 15 minutes. Repeated calls can receive the same upstream model run. No background service is installed.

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

Backfill only requests archived weather for rated evenings, in small batches. Repeat to continue. A single event can also be fetched with `python sunset.py replay patiala 2026-12-09 --lead 180`. Replay selects the latest six-hour cycle at least seven hours before the decision time. That lag is an assumption. Actual historical release times can differ. It skips GFS and ICON before 2 April 2026 and requires an IFS run from 14 March 2024 onward. Early IFS data can include hindcasts. No present-day haze estimate is inserted into an old forecast.

## Train and evaluate

Use a consistent lead. For a three-hour decision, collect a prediction between three and six hours before sunset. The latest eligible snapshot wins. A two-hour prediction cannot enter that evaluation. Use separate runs for 45, 180 and 360 minutes. The live lookback is capped at the shorter of three hours and the requested lead. Archive training requires an exact lead. Live experiments can overlap. Do not pool their sample counts.

    python sunset.py train --lead 180
    python sunset.py train --lead 180 --holdout kochi
    python sunset.py train --kind replay --lead 180 --export archive-v1.json
    python sunset.py train --lead 180 --export live-v1.json
    python sunset.py predict patiala --weights live-v1.json

The target is a majority of ratings at 4 or 5. Tied votes are excluded. Each coordinate and date counts once at a given lead. Use consistent reference coordinates for observers from the same site. Training requires multiple dates and both outcomes among the earlier dates. Unrated snapshots are excluded.

The last 20% of unique dates, rounded up, are reserved for evaluation. An optional named site is excluded from training on every date and tested on those later dates. The holdout matches that coordinate only. Neighbouring locations may share weather, so a regional study needs wider exclusions. Compare five scores on the exact same test events.

| Output | Question |
|---|---|
| overhead_only | How far can local cloud layers alone get us? |
| without_path | How did v0.1 score local weather and haze alone? |
| v01 | How did v0.1 score the first three sunward samples? |
| prior | How does v0.5 compare with v0.1? |
| candidate | Does the learned correction improve the full baseline? |

Recall measures the share of worthwhile sunsets caught when recommending the highest-ranked third of evenings. Precision measures the share of those outings that were worthwhile. Ties receive proportional credit. Brier score measures squared error on the binary target, lower is better. The heuristic uses a provisional logistic mapping for this comparison. Treat small or single-class tests as diagnostics only.

The candidate adds an L2-regularised logistic correction to the fixed baseline logit. JSON contains the centering values, weights and held-out report. Export refits on all eligible dates except any excluded site. It never overwrites a file or replaces the baseline. Only explicitly supplied weights are used. Replay weights applied to live data omit aerosol information to match archive training and remain experimental. Avoid claiming improvement until later, geographically diverse live observations confirm it.

## What the score uses

- Solar time and azimuth use the [NOAA approximation](https://gml.noaa.gov/grad/solcalc/solareqns.PDF) and an unobstructed horizon. Hills, buildings, observer elevation and local shadows are excluded.
- The model samples the observer and points 25, 75, 150, 250 and 350 km toward sunset, including offshore grid cells. Cloud fractions are proxies for obstruction. The approach cannot directly measure cloud optical thickness or find every narrow gap. [NOAA's sunset explanation](https://www.atms.unca.edu/cgodfrey/cimms/html/metr2603/colors_sunset.htm) gives physical context.
- Each global weather model is scored separately. Mid and high clouds can catch colour. Low clouds along the path can block sunlight. Clear skies get a separate warm-horizon score. Rain, very high humidity and aerosol loading can reduce the score. Coefficients, distances and thresholds are hand-set. The model includes no US sunset ratings.
- The learned features include seasonal sine and cosine terms and model disagreement. There is no hard-coded national monsoon calendar. Indian regional skill must be measured using Indian observations across seasons.
- No image model is included. Photos can support later review with permission, but no prediction or photo can give itself a training label here.

## Verification and attribution

Offline tests cover geometry, weather parsing, missing values, cache behaviour, archiving, labels, city and date splits, training and JSON export. The year sweep checks 4,380 city-days for plausible times and directions. Independent reference checks use rounded [Timeanddate city tables](https://www.timeanddate.com/sun/india/patiala?month=12&year=2026) for 10 December 2026. Maximum differences at the 12 sites were 78 seconds and 0.52 degrees. These are geometry checks only.

The offline demo uses local forecast cloud percentages and rain from MET Norway (CC BY 4.0) via Astronight for [New Delhi](https://astronight.app/stargazing-forecast/india/new-delhi) at 5 pm on 13 November 2026 and [Mumbai](https://astronight.app/stargazing-forecast/india/mumbai) at 6 pm on 10 November 2026, using the hours printed on the forecast tables. Relative humidity and distant clouds are hypothetical. The display is a sensitivity test, not a historical reconstruction. No demo data enters training.

Live forecasts are adapted from [Open-Meteo](https://open-meteo.com/en/docs), ECMWF IFS, NOAA GFS and DWD ICON. [Aerosol optical depth](https://open-meteo.com/en/docs/air-quality-api) is from the Copernicus Atmosphere Monitoring Service (CAMS) via Open-Meteo. [Single Runs](https://open-meteo.com/en/docs/single-runs-api) supplies archive data. Retain attribution for modified data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The free endpoints are for [noncommercial use within provider limits](https://open-meteo.com/en/terms). Multi-location calls may count more than once. No paid fallback is configured.
