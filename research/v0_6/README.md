# Saanjh 0.6 · Experimental weather model

## Browser comparison

The website offers the [adjusted single-window index](../v0_7/HIGH_SCORES.md) alongside v0.5. This is a browser approximation using the full 16-point GFS cloud snapshot at sunset. It has no dedicated advice threshold. The comparisons below concern the original archived weather study.

After reproducing this study and the high-score mappings, run the following from the repository root with the research Python environment. The first command checks the tracked artifact and compares the JavaScript predictions with Python. Use the second only when intentionally regenerating the model.

```sh
python -B -m research.v0_7.export_browser
python -B -m research.v0_7.export_browser --write
```

The exporter pins the mapping digest. It keeps numeric splits, leaf values and the percentile lookup for the browser. Only load a trusted local training bundle. If you update the export, bump the service worker cache, rebuild the standalone page, run the project checks and commit the two generated artifacts with the source. The deployed site needs no Python ML runtime.

## Original study

**16 December 2026 · Offline only.** Carry the two-window model into a prospective comparison in India. Keep the live forecast unchanged. The model ranks evenings by expected sunset posting activity. Interpreting its 0–100 index as a probability of seeing a beautiful sky would be misleading.

## What improved

[Stanford's city-day labels](https://cs.stanford.edu/~emmap1/sunset_paper.pdf) cover 1,791 evenings across ten US cities on 180 observed dates from November 2015 through May 2016. Of those evenings, 270 qualified as high-activity events after the study's adjustment for posting trends. The original adjustment uses the whole study period. This limits the independence of any retrospective test.

Each table cell shows **ROC AUC / precision among the top 15%**. AUC measures how often a high-activity evening outranks a negative example in the same city and period. Precision measures the share of picks that met the high-activity target. A 15% budget is a retrospective comparison requiring the entire test period. We use the [Phase 1 evaluation rules](../EXPERIMENTS.md), with equal city weights and fractional credit for ties.

| Method | Later dates | Unseen cities | Both together |
|---|---:|---:|---:|
| 0.5 with reduced inputs | .662 / 30.9% | .700 / 33.1% | .676 / 30.2% |
| Phase 1 classifier | .741 / 40.6% | .772 / 41.7% | .763 / 37.7% |
| Phase 1 ranker | .748 / 36.0% | .768 / 42.2% | .782 / 34.2% |
| 0.6 single window | .761 / 41.7% | .773 / 43.0% | .779 / 34.5% |
| 0.6 two windows | .772 / 40.4% | .788 / 44.0% | .808 / 40.2% |

- **Later dates.** Start with 60 observed dates, forecast the next 30 and expand four times. There are 1,191 test rows. The two-window model had the best ranking, while the single-window model had better precision.
- **Unseen cities.** Withhold each city in turn. Training and evaluation dates overlap. All 1,791 rows receive held-out predictions.
- **Both together.** Train on the first 120 dates from nine cities and predict the last 60 dates in the omitted city. Repeat for each city. There are 591 test rows, 90 positives. A fixed two-window cutoff of 50 produced 65 picks, 27 hits, 38 false alarms and 63 misses. The slider in the report counts individual evenings. These totals use different weights from the table.

On the combined test, the paired 95% AUC difference for two windows versus one was +.013 to +.057, versus the previous ranker +.008 to +.059 and versus the previous classifier −.012 to +.080. The classifier comparison remains uncertain. Intervals use 1,000 seven-day block resamples shared across cities with fitted predictions fixed. We tried the second window after inspecting the first results. The tests overlap, model selection uncertainty is excluded and none of these numbers establish performance on fresh dates.

## How it works

The implementation initializes new CatBoost models in every fold. It uses only low, middle and high cloud fractions along the existing solar geometry. The viewer and three parallel tracks supply 16 locations at distances up to 350 km. The 36 inputs summarize layer cover, changes along each path, differences between paths, and whether nearby middle or high clouds coincide with a more open corridor. These interactions approximate visibility and illumination. They cannot measure optical thickness, exact height or aerosol effects.

The modified [NCEP GFS archive from NSF NCAR](https://doi.org/10.5065/D65D8PWK) supplies six-hour means at forecast leads +6 to +12 and +12 to +18 from one 12 UTC run. The single-window variant uses the block containing sunset. The two-window variant interpolates between the block midpoints, clamped to the available interval, and adds 11 changes between blocks. Both blocks belong to the same initialization. We require eight hours between initialization and the decision 45 minutes before sunset. Actual publication times are unverified.

One classifier learns the published high-activity flag. One regressor learns the relative rank of adjusted activity within each training city, recomputed using training rows alone. Three random seeds per task reduce sensitivity to a single fit. We average both outputs with equal weights and multiply by 100. Scores from earlier versions, images, timestamps, dates, city names and ratings are excluded from the predictors. City names only group targets and define splits. The reduced 0.5 baseline uses the existing sunset frame calculation with GFS only, dry neutral weather, no measured aerosols and no vertical profiles. The full live system has additional inputs.

## External checks

The [camera pilot](../CAMERA_RESULTS.md) uses 1,333 matched training rows before May 2016. Weather predictions are computed separately before joining 57 evenings to median image scores. The two-window model agreed with the image judge on 57.9% of pairs at Yosemite and 57.5% at Sequoia. The previous ranker reached 62.4% and 63.5%. No volunteer outcomes were available. The image judge cannot decide which forecast was correct.

For India, `replay.py` uses a single archived 00 UTC [Open-Meteo GFS Global run](https://open-meteo.com/en/docs/single-runs-api) and a decision three hours before sunset. Modified Open-Meteo data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We approximate both means with trapezoidal averages of 13 hourly forecasts. This differs from the historical US product. Missing points or hours stop the replay. There is no fallback to later observations.

Before release, freeze predictions on consecutive Indian dates including ordinary evenings, compare to full 0.5 at the same decision times and locations, and collect direct blind human ratings. Check precision, missed exceptional evenings and false alarms across cities and seasons before choosing a cutoff.

## Reproduce from the repository root

Use the Python environment, Stanford labels, GFS grids and saved Phase 1 predictions from the [Phase 1 guide](../phase-1-weather/README.md). The camera check additionally requires the [Phase 3 local pairs](../phase-3-cameras/README.md). All generated files stay in ignored `local-data/saanjh-0.6/`. Only load locally trained bundles you trust.

```powershell
& $python -B research/v0_6/test_model.py
& $python -B research/v0_6/archive_rows.py
& $python -B research/v0_6/study.py
& $python -B research/v0_6/transfer.py
& $python -B research/v0_6/temporal.py
& $python -B research/v0_6/verify.py
& $python -B research/v0_6/dashboard.py
node research/v0_6/check_dashboard.mjs
& $python -B research/v0_6/pilot.py
```

Open `local-data/saanjh-0.6/comparison.html` locally. `weather.joblib` is the single-window fit and `temporal.joblib` is the two-window fit. The evaluation uses separately trained models. Run a two-window India replay with a past date. Only `--fetch` requests uncached weather. For a saved Saanjh export with all 16 GFS points, use the single-window command. It cannot reconstruct two six-hour windows from a sunset snapshot.

```powershell
& $python -B research/v0_6/replay.py patiala 2026-12-09 --fetch
& $python -B research/v0_6/predict.py local-data/forecast.json
```
