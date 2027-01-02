# Saanjh v0.8 research candidate

**Decision on 2 January 2027. Keep v0.8 offline.** The model picked more strong changes in a small shortlist but fell behind two-window v0.6 on peak warmth. The camera results do not establish better advice for people. No website, production model or API depends on this study.

## What changed

The direction study shared with the project motivated two questions. Can a model estimate whether light reaches a cloud and whether an observer can see it? Does it actually need the direction of the sun? This is a new camera-colour experiment. The manuscript studied direct sunlight near an event. We did not reproduce its irradiance study, use its code or train on its labels.

1. Sample 16 GFS points relative to the sun. Inputs are only the low, middle and high cloud fractions at the observer and on three parallel paths. Never supply the compass direction, date, camera or location identifier to the estimator.
2. Approximate a ray at 4° elevation crossing layers centred at 1.5, 5 and 10 km. Interpolate cloud fractions at the crossing distances. At 0° and −2° estimate how much nearby middle or high cloud could catch light along each path, accounting for curvature, intervening layers and low cloud obscuring the view. These are geometry proxies. The model has no measured cloud heights, optical depth, terrain or aerosol inputs. The three angles probe one cloud field, with no inference of temporal change from twilight samples.
3. Fit two ridge regressions on **355** paired SkyPixel evenings from 2 May through 30 September 2025, at Calgary (123), White Rock (118) and Whistler (114). Use equal site weights, within-site midranks and a fixed penalty of 0.5. Targets are signed colour change and peak warmth from the [camera study](../v0_7/TRANSFER.md). Average the two bounded predictions. Scores are relative indices, not star ratings or probabilities. Fit an independent local-only control on the same examples.
4. Save parameters and predictions before matching later camera observations. No manual Patiala dates, Burnaby scores or website ratings were fitted. The earlier studies already inspected these benchmark cohorts. They are held out of this fit, not a fresh confirmation.
5. The training and western tests use the native six-hour average covering sunset from the same 12 UTC GFS cycle as v0.6. For compatibility with saved forecasts, the main Burnaby and visitor comparisons use instantaneous sunset layers. This change in inputs can affect performance. Also show the Burnaby six-hour reconstruction separately.

## Seven other SkyPixel locations

The [previous transfer schedule](../v0_7/TRANSFER.md) contains 1,407 site-evenings after training, 1 October 2025 through 19 April 2026. Only **644** had both usable camera outcomes. Missing or stalled cameras can bias coverage. These results average sites equally. Agreement measures correct ordering among unequal pairs, with half credit for tied predictions. Precision selects 15% of evenings per site and measures what fraction actually fell in the top 15% by colour change, splitting ties fractionally.

| Method | Change agreement | Peak agreement | Top-change precision |
| --- | ---: | ---: | ---: |
| Reduced v0.5 | 56.6% | 63.2% | 19.5% |
| v0.6 single | 61.6% | 64.7% | 32.9% |
| v0.6 two-window | 62.5% | 65.7% | 29.9% |
| Original v0.7 | 61.7% | 64.7% | 29.6% |
| Change v0.7 | 62.9% | 63.0% | 32.9% |
| Local-only v0.8 | 61.4% | 59.7% | 33.3% |
| v0.8 | 62.6% | 63.1% | 34.9% |

The reduced v0.5 comparison lacks humidity measurements, rain, aerosol and pressure profiles. Do not equate it with the live model. The existing week-block bootstrap gives 95% intervals for v0.8 minus two-window v0.6 of −1.8 to +2.0 percentage points for change and −4.5 to −0.5 for peak. Relative to local-only, the peak difference is +0.9 to +6.0 points. Intervals condition on fitted models and these locations. Shortlist precision is descriptive.

### Direction check

Rotate the three sample tracks in 45° steps, leaving time, site and fitted parameters fixed. Use only the 426 evenings at five sites where all eight directions fit the archived grid. Agreement at the true direction versus the opposite was 60.5% versus 58.6% for change and 61.4% versus 60.2% for peak. The maximum occurred at +90° for change and −45° for peak. This does not demonstrate that the model learned the light path. Do not optimise the angle on these outcomes.

A sunrise swap requires independent morning forecast cycles and observations. The archived evening grids do not cover the equivalent sunrise windows. The rotation check cannot isolate prevailing weather from light direction on its own. Next, freeze equivalent pre-event schedules for sunrise and sunset with the same sites, including seasonal changes in wind direction, and compare to local-only and reversed controls. For user-facing calibration, collect fresh Indian forecasts and direct ratings across several locations and lead times.

## Steven's 50 Burnaby evenings

See [the pinned daily reports and limitations](../burnaby/README.md). Both browser models were checked against their website functions in the original replay. The local gallery includes all previous comparisons, image judges and satellite controls. The full result CSV includes v0.1 through v0.8. Some satellite methods cover 49 dates and the earlier NCAR study covers only 28. A crop judge sees an image after sunset and cannot forecast it.

| Method | All 50 | Stable 41 | Grey calls ≥36 out of 36 | Colourful misses <36 out of 3 |
| --- | ---: | ---: | ---: | ---: |
| Website v0.5 | 68.8% | 69.0% | 3 | 2 |
| Website v0.6 | 77.7% | 74.9% | 0 | 2 |
| Original v0.7 | 73.8% | 73.1% | 26 | 0 |
| Change v0.7 | 76.6% | 73.7% | 4 | 1 |
| Local-only v0.8 | 73.9% | 71.0% | 10 | 0 |
| v0.8, six-hour reconstruction | 76.5% | 73.7% | 7 | 0 |
| v0.8, sunset snapshot | 78.7% | 75.3% | 9 | 0 |

The first two columns are ordering agreement with the report's daily colour score. At 65 the snapshot candidate flagged no evenings at all. Both thresholds come from the production heuristic and are illustrative for the other models. The three colourful examples cannot justify picking new thresholds.

## Reproduce locally

Use the trusted local bundles and data from [Burnaby](../burnaby/README.md) and [camera transfer](../v0_7/TRANSFER.md). Run from the repository root in the research environment with NumPy, pandas, SciPy, CatBoost, the existing ML dependencies and time zone data. The first three commands use only local files.

```sh
python -B -m unittest research.v0_8.test_model research.v0_7.test_visitors research.burnaby.test_replay
python -B -m research.v0_8.freeze --fit
python -B -m research.v0_8.evaluate --evaluate FROZEN_SHA256
```

Use the digest printed by the fit. This run produced `31eda0896693bfac2429b977634a618cd3b62352aa5e34ef1b7192a1c7af4de1`. Previous input digests are checked before scoring. All outputs stay under ignored `local-data/saanjh-0.8/`. Open `gallery.html` locally. Read `burnaby-metrics.csv`, `burnaby-decisions.csv` and `results.json` for method coverage, both thresholds, intervals and all rotations. Do not publish the gallery, observations, images or fitted parameters.

### Private visitor comparisons

Only run on demand using the [private consent workflow](../v0_7/HIGH_SCORES.md#private-website-feedback) and linked project. Do not log credentials or individual records.

```sh
vercel env run -e production -- python -B -m research.v0_8.visitors --evaluate FROZEN_SHA256
```

The workflow validates latest revisions, matches only a visitor's own saved forecast, requires 16 GFS cells and selects one eligible forecast per place and date after excluding tied votes. It keeps the existing aggregate-only photo check separate from inference. Replays v0.1–0.5, v0.6 percentile and adjusted variants, and v0.8 on available snapshots. v0.7 and two-window v0.6 require two six-hour means and cannot be reconstructed. The optional diagnostic uses the eligible median stars mapped to 0, 25, 50, 75 and 100 and reports the mean absolute gap. This scale is illustrative. Review majority votes and misses at 65 separately. Never fit to this check. Keep `visitors.json` and console results private.
