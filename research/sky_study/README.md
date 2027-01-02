# Can satellite imagery improve the advice to go outside?

A research-only experiment. The website and the rating endpoint do not load this directory. Run commands at the repository root. All outputs, intermediate predictions, source data and reviewer files stay under ignored `local-data/`. Only publish code, synthetic tests and aggregate findings. Confirm permission before training on third-party material, sharing files or publishing any derived model.

## Phase 1 · Measure the outcome

Use Python 3.12. These commands assume PowerShell.

```powershell
uv venv --python 3.12 local-data/sat-env
$py = "local-data/sat-env/Scripts/python.exe"
uv pip install --python $py -r research/sky_study/requirements.txt
& $py -B -m unittest discover -s research/sky_study -t .
& $py -B -m research.sky_study.cameras
```

Place the [SkyPixel snapshot](https://github.com/funvill/skypixel/tree/c1f3781bd145b1c8178303a9aeb6d12defdd869b/images) by Steven Smethurst under `local-data/skypixel-audit/skypixel/images/`. Only the five subfolders named in `cameras.CAMS` and their original `output.json` files are needed. No weather backfills or chart pixels. Use the [Brown study](../phase-2-images/README.md) with references for the optional `local-data/image-study/held-out.csv` comparison.

Each camera contributes one mean colour per timestamp. Assume Pacific wall time, with approximate sunset at the supplied town reference point. Verify clocks, source delays, crop changes and actual horizons before formal evaluation. Require 11 of 13 samples at five-minute intervals within two minutes, the centre sample and five distinct colours. Run this test for the sunset hour and a baseline hour centred 90 minutes earlier. The change is the difference between the means of the three largest (R − B)/(40 + R + B) values in those hours. A blue sky fading to grey can score highly. Each town uses the median across **all** its cameras. Missing views exclude the evening. Peak time is the minute of maximum warmth on the sampled grid, with later times breaking ties.

`camera-targets.json` contains 182 White Rock evenings and 184 Whistler evenings. `camera-summary.json` compares matched camera pairs on dates with both a seven-day shift and a 90-minute earlier control. The table reports Spearman correlation. Brightness and saturation use sunset-hour means.

| Pair in CAMS order | Days | Fixed red excess | Change | 7 days apart | Earlier | Brightness | Saturation |
|---|---:|---:|---:|---:|---:|---:|---:|
| White Rock 1–2 | 150 | .177 | .463 | .215 | −.039 | .653 | .313 |
| White Rock 1–3 | 125 | .318 | .725 | .208 | .230 | .455 | .432 |
| White Rock 2–3 | 127 | .107 | .530 | .076 | .128 | .533 | .377 |
| Whistler 1–2 | 131 | .340 | .497 | −.062 | .338 | −.359 | .553 |

The change signal beats fixed warmth across the four pairs. Brightness or saturation sometimes shows stronger agreement. Camera agreement can reflect shared light loss and exposure. These are development dates, with no independent human outing verdicts.

**Separate human comparison.** Across 1,632 unequal beauty pairs within cameras from 440 Brown twilight images, upper-crop warmth agreed with people 58.3% of the time, saturation 60.4%, NIMA 59.1%, LAION 57.5% and the frozen CLIP judge 70.4%. Each pair counts equally here, while [the earlier 73.0% result](../CAMERA_RESULTS.md) weights cameras equally. Brown mixes sunrise and sunset and rates the full scene. A single frame cannot validate a temporal change.

## Evaluation protocol before satellite replay

Use all 61 local dates in October and November 2025 in both towns. Freeze satellite estimates before opening camera targets. Use a common decision 45 minutes before the earlier sunset, and at least five minutes between file creation and that decision. Creation time alone cannot prove historical availability. Compare a local cloud baseline, static sunward geometry, motion and an opposite-direction control. Report coverage and within-town rank correlation on identical dates. October is development, November a later diagnostic. Both months have already appeared in the camera study. Never promote a model using this proxy alone.

For an eventual release, compare against actual saved live predictions, on fresh Indian dates and unseen regions, at similar recommendation rates. Measure false trips, misses, skipped observations and stability across cities. Keep the public score unchanged while evidence is incomplete.

## Phase 2 · Frozen GOES-18 replay

```powershell
& $py -B -m research.sky_study.archive --fetch
& $py -B -m research.sky_study.forecast
& $py -B -m research.sky_study.evaluate 3306ee04e82d1de7dddb4ff7e6c9f8d28ea0d3bd3704a4dbda5a1c2e9e9d4493
```

The first command caches about 700 MB from [NOAA on AWS](https://registry.opendata.aws/noaa-goes/). Without `--fetch` it rebuilds the manifest from the cache. Each day needs three synchronized regional [cloud height](https://vlab.noaa.gov/web/towr-s/goes-cloud-top-height) and binary mask pairs (ACHAC and ACMC), ten minutes apart. File names and NetCDF times must agree. The output pins the manifest including file hashes. Use the printed prediction digest for a new experiment, and record any change before opening outcomes. No weather data, ratings or images enter the prediction step.

Decode only good-quality pixels. Project heights (nominal 10 km) and masks (2 km) onto a 4 km grid with a single [parallax](https://repository.library.noaa.gov/view/noaa/52613) correction. A single displacement minimizing two successive mask and height differences across the central 160 km approximates motion. Project at 75%, 100% and 125% of that speed. Estimate light reaching cloud patches 8–64 km ahead over curved Earth from 20 minutes before to 30 after sunset. Penalize blocked rays up to 320 km, assume 4 km for missing cloudy heights, discount unknown rays and abstain with too little coverage. The local baseline favours mixed sky via 4p(1−p) for cloud fraction p. Static removes motion. Opposite rotates the geometry 180 degrees with the same solar elevation.

### Results and decision

Of 122 scheduled site-evenings, 18 lacked satellite sequences, 18 more lacked a complete set of predictions, and 18 lacked camera labels. These exclusions overlap. 72 remained with all methods available. The table gives Spearman correlation with **change in colour**.

| Town and period | n | Local | Static | Moving | Opposite |
| --- | ---: | ---: | ---: | ---: | ---: |
| White Rock Oct | 24 | .369 | −.701 | −.722 | −.662 |
| White Rock Nov | 16 | .529 | .018 | .176 | .338 |
| Whistler Oct | 27 | .281 | −.569 | −.569 | −.449 |
| Whistler Nov | 5 | .205 | −.300 | −.300 | .600 |

**Reject this candidate for deployment.** The local baseline outperformed motion in both towns overall (.376 versus −.451 and .285 versus −.562). Displacement was zero in 86 of 104 estimates. The 4 km steps, uniform scenes, mountainous horizons and proximity to the northern scan edge limit inference. These are illumination heuristics without optical depth, terrain, aerosol or multilayer retrievals.

For unique predicted peaks the median absolute timing error was 15 minutes in White Rock (37 events, sunset baseline 15) and 8.75 minutes in Whistler (30, baseline 13.75). At Whistler eight of the ten largest changes had zero median positive red excess, and change correlated −.632 with saturation. Losing blue can appear to be warming. Do not flip the sign or train on this as beauty. Future research needs independent outcomes and higher-resolution motion. No direct comparison with live Saanjh or proof of human benefit is possible on these records.

## Phase 3 · Blind volunteer review

Reproduce [the existing NPS pilot](../phase-3-cameras/README.md) including reference scores. Run these commands with the environment above.

```powershell
& $py -B -m research.sky_study.review
# Optional smoke test with installed Chrome
uv pip install --python $py playwright
& $py -B -m research.sky_study.check_review
```

Open one of `local-data/sky-study/review/pack-1.html` through `pack-5.html` locally. Use only for private evaluation. Images from the [National Park Service air quality cameras](https://www.nps.gov/features/ard/webcams/) are embedded after a border crop and resizing. No network is required. Check [NPS reuse terms](https://www.nps.gov/aboutus/disclaimer.htm) before distributing material.

- Use at least three independent consenting reviewers per pack. Ask each to select their favourite frame and judge the sky. Right means pretty, down ordinary, left skip. Arrow keys and buttons also work. An untouched selection defaults to the middle frame. Do not infer peak timing from these selections.
- One hidden repeat checks consistency and contributes no additional vote. Reviewers can undo a choice and opt in to download responses. The organiser places one final JSON export per session under `local-data/sky-study/review/votes/` and reruns the review command. The organiser must prevent one person from repeating sessions.
- Results count skips separately. Require at least three non-skips per evening. Omit tied majorities from the pair comparison. Compare opposite verdicts from the same camera with half credit for tied scores. Agreement with volunteer judgements of these photographs cannot validate an actual outing.

Initial run: five packs, 57 distinct Yosemite and Sequoia evenings from May 2016, zero human sessions. This checks the existing image and weather models. Neither the dates nor the cameras coincide with the GOES-18 replay. Keep those studies separate.

### Independent measurement check · Burnaby

The separate [Project Sunset report](https://github.com/funvill/project-sunshine/blob/7d89abccf8357f3abcbc7d91c6500636298c8e3b/reports/days.json) measures the proportion of bright warm pixels. Save the original bytes as `local-data/skypixel-audit/days.json`. Dates were previously inspected, so this is a diagnostic using another outcome, not a blind validation set. Do not use the weather rows, as they can arrive too late.

```powershell
& $py -B -m research.sky_study.burnaby --fetch
& $py -B -m research.sky_study.burnaby --evaluate ba8e9b6c29bbfa72f5b6621772ac7100553403e191e3bb026e6ffe0afe418306
```

Estimate sunset at a city reference point. Allow 50 minutes and verify at least 45 minutes against each reported local sunset. Use all 28 evenings with the stable wide-camera setup from 21 November through 18 December 2026. All 28 had scans and 27 had complete methods. Warm-sky rank correlations were .273 for the mixed-cloud baseline, −.359 for static illumination, −.290 for motion and −.329 for the opposite direction. The moving model ranked 26 November below both adjacent grey evenings. The simpler baseline put it first. The same problem persists under a different colour measurement. Absolute scores from different cameras remain incomparable.

## Phase 4 · Prospective Indian pilot and release check

The rejected model cannot run over India from GOES-18. This offline harness is ready for comparable, locally validated inputs such as approved INSAT products. It does not schedule remote jobs, ask people to participate or make public recommendations. The following is a proposed January–March 2027 schedule, not a claim of enrollment.

```powershell
& $py -B -m research.sky_study.trial 2027-01-01 90 --init
# After adding both predictions, before the cutoff on each observation day
& $py -B -m research.sky_study.trial 2027-01-01 90 --seal
# After ratings arrive
& $py -B -m research.sky_study.trial 2027-01-01 90
```

The folder `local-data/sky-study/india/2027-01-01-90/` holds CSV templates, a local schedule, timestamped checksums and a report. Times require ISO offsets. Dates use the Indian local calendar. Site keys are `patiala`, `new-delhi`, `mumbai`. Choose previously unseen cities and dates for the final test and lock model versions, cutoffs and an adequate sample size **before** recruiting. Do not use the selected Patiala anecdotes as test labels.

1. Add two rows per location and day to predictions.csv, one each for `live` and `candidate`. Include fixed version IDs, availability of the latest input, actual issue time and a yes/no recommendation. Leave probability blank unless calibrated independently. Do not divide a heuristic index by 100. Retain time-stamped inputs separately. Both forecasts must exist and be sealed by 45 minutes before sunset. The pilot permits inputs available within 90 minutes of that cutoff. A local receipt detects edits, but cannot authenticate a device clock.
2. Invite people on a fixed schedule independent of the prediction. In ratings.csv record one consented response per observer code and evening, after sunset within six hours, with consent `yes` and verdict `worth`, `ordinary`, `blocked` or `unsure`. Use only in-person reports. More than two non-skips and a strict majority are required. Keep personal data and all CSVs local.
3. Optionally import permitted station observations into station.csv. Compare measured visibility in km and cloud fraction in percent against time-matched archived weather forecasts issued by the cutoff. Retain the closest observation in time per field, breaking ties by station distance, within 50 km and 90 minutes of sunset. Check units and observation codes before importing. No IMD data enters predictions or the browser.
4. The screening report requires 80% paired coverage, at least 30 eligible evenings and 10 recommendations per method per city, recommendation frequencies within two percentage points, no additional misses or city precision losses, an overall gain of at least five percentage points and a positive lower bound for the paired 95% interval. Resample common calendar-week blocks across cities 2,000 times, requiring eight weeks of evidence. These are pilot thresholds, not a power calculation. Even a pass only opens manual review. Check held-out regions, seasonal stability, missingness and sample size separately before considering release.

Initial private dry run: 270 scheduled city-evenings, zero sealed pairs, zero human outcomes. Decision **hold**.

### Collect the two browser scores

The local collector pairs the website score with the retired v0.6 comparison in research. It uses Python 3.12 and Node.js 22+. Initialize a new panel once with the trial command above. Do not initialize again for an existing panel. The first line below previews today's windows in IST without a network call. The second waits for today's windows only. Run it once per observation day before the earliest window, on one connected computer with an accurate clock. The third command verifies seals and reports matched outcomes.

```powershell
& $py -B -m research.sky_study.capture 2027-01-01 90
& $py -B -m research.sky_study.capture 2027-01-01 90 --today
& $py -B -m research.sky_study.trial 2027-01-01 90
```

At each public city reference point, request the current weather once between 55 and 45 minutes before sunset. The browser modules compute standard v0.5 and adjusted single-window v0.6 from the same request. The collector requires all 16 GFS samples, records the actual times and stores the weather packet and source digest locally. Availability is local receipt time. The upstream publication time is unknown. The seal covers the two decision rows. Keep input JSON files as additional records. Any change to the browser source digest requires a separate study.

This screen compares **scores ≥65**. It does not reproduce the timing and uncertainty checks in the website's advice. The v0.6 threshold is exploratory. Leave probabilities blank. A late, incomplete or failed capture cannot be replaced with a replay. Check the missing and sealed counts separately. Keep observer forms independent of the website's feedback store. The command neither enrolls people nor installs a scheduled task.

## Follow-up · Does foreground visibility explain the failure?

Run `& $py -B -m research.sky_study.visibility` after both forecasts. The test verifies both frozen digests, multiplies the moving result by the clear fraction in the local mask, and repeats the adjustment facing away from the sun. The open fraction alone is an additional control. This coarse measure cannot establish line-of-sight visibility or actual cloud bases. We chose it **after** inspecting these evenings.

| Town | Matched | Local mixed | Original motion | Adjusted motion | Adjusted opposite | Open fraction only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| White Rock | 40 | .376 | −.451 | .270 | .309 | .638 |
| Whistler | 32 | .285 | −.562 | .266 | .386 | .469 |
| Burnaby | 27 | .273 | −.290 | .273 | .273 | .269 |

The rows use different colour targets. Do not pool the towns. At Burnaby, 22 of 27 adjusted predictions were zero. The adjustment fixes the direction of correlation, yet reversing the viewing direction does as well or better in every row. Open fraction alone is especially associated with the blue-to-grey sensitive SkyPixel target. This is poor evidence for a beauty predictor. **Keep both versions offline.** Next, test the link between colour and people's choices on independently reviewed, time-matched sequences, with verified camera geometry and illumination data. Do not add public tiles, notifications or deployment infrastructure for a failed candidate.
