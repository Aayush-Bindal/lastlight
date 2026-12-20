# Saanjh · activity calibration and camera colour prediction

See [Testing high v0.6 scores](HIGH_SCORES.md) for the conservative display index, the cost in missed events and the full-season camera comparison.

The [private website feedback check](HIGH_SCORES.md#private-website-feedback) evaluates frozen single-window scores on consented submissions. Install Pillow from the root requirements for the synthetic photo tests.

The website offers the [adjusted single-window browser comparison](../v0_6/README.md#browser-comparison). Training, camera scoring and evaluation stay offline after data collection. The website keeps v0.5 advice and thresholds. Keep third-party files, predictions, receipts and training bundles in ignored `local-data/`. Only load trusted local bundles. No Patiala date, observation, score threshold or rating is used to fit, calibrate or select a model. Never interpret a Canadian camera rank or US posting probability as someone's likelihood of enjoying an Indian sunset.

## Study design

**v0.6, both variants.** Preserve each [original CatBoost model](../v0_6/README.md) and index. Estimate two additional quantities from expanding-time predictions on other dates.

* An activity probability uses a logistic calibration on the event log odds and centred order score. Both slopes are nonnegative. A penalty shrinks coefficients towards the original event predictor. Compare probability to the event predictor with Brier score, log loss and ten equal-width calibration bins (ECE). Lower is better. The published [Stanford flag](https://cs.stanford.edu/~emmap1/sunset_paper.pdf) identifies the highest 15% of adjusted posting activity per city. Its full-period normalization limits independence.
* A relative score uses the midrank of the original index in an earlier prediction distribution. Interpolate between reference points and cap outside the range. A 75 means higher than roughly three quarters of reference forecasts. Measure separation by the mean score among positives minus the mean among negatives. Also report AUC to distinguish score spacing from better ordering.

Evaluate the last 60 of 180 observed dates. Train each calibrator on predictions for dates 61–90 and 91–120 made with the previous 60 and 90 dates respectively. Refit the base on dates 1–120. For regional transfer, exclude the entire test city at every step and predict only that city on the last 60 dates. In the later-date comparison use all cities. Weight cities equally. Paired uncertainty uses 2,000 calendar-week block resamples across cities on pooled Brier differences with fixed forecasts. These are held out from fitting but the project has inspected Stanford results previously. Fit final research mappings separately on all 1,191 expanding-time v0.6 predictions.

**v0.7.** Predict the strength of warm camera colour from archived forecast layers. [Steven Smethurst’s SkyPixel](https://github.com/funvill/skypixel/tree/c1f3781bd145b1c8178303a9aeb6d12defdd869b/images) supplied measurements for the [earlier satellite checks](../sky_study/README.md). The v0.6 training set contained none. Use original output.json only, exclude weather gap fills and never enter camera measurements as predictors.

- Use every other date from May 1 through November 30, 2025 regardless of recorded colour. Fit on White Rock, Whistler and Calgary before October. Test on October–November in those places and separately on two previously unused Tofino views during the same later period. Exclude all Tofino dates from fitting. Also test on the stable Burnaby camera setup in [Project Sunset](https://github.com/funvill/project-sunshine/blob/7d89abccf8357f3abcbc7d91c6500636298c8e3b/reports/days.json) from November 21 through December 18, 2026. Burnaby measures bright warm area rather than RGB averages. These dates and the original two BC locations have been inspected in another experiment.
- Score the top three samples for red relative to green and blue, discount dim scenes and compare with the same camera 90 minutes earlier. Require an absolute warm component so a blue-to-grey transition alone cannot earn a high score. Train a regularized linear model on within-camera ranks, averaging cameras at each place and date. No location, day, camera ID, test-period statistics or co-located outcome in predictors. Use fixed physical cloud features and the previously frozen US models. Include a weather-only ablation, simple cloud baselines and an opposite-direction control.
- Evaluate within-site rank correlation and agreement on unequal pairs. Never mix the two camera targets. These are proxy experiments. They cannot establish human appeal, colour hue, deployment readiness or performance in India.

## Results for both 0.6 variants

Each comparison covers the same 591 evenings from 20 March to 31 May 2016, including 90 positives. The regional protocol also withholds the city. Both original regional predictions matched the archived v0.6 runs within 1e-9. A wider activity gap is useful for reading a scale. It did **not** improve ordering.

| Forecast | Test | Original gap → percentile gap, points | AUC for both | Brier, original → logistic → anchored | ECE, original → anchored |
|---|---|---:|---:|---:|---:|
| One window | Later dates | 14.72 → 22.74 | .7861 | .11791 → .11903 → .11530 | .11737 → .11224 |
| One window | Later and omitted city | 14.59 → 22.58 | .7792 | .12001 → .12189 → .11697 | .11939 → .11298 |
| Two windows | Later dates | 14.90 → 24.43 | .8138 | .11232 → .11573 → .11355 | .11724 → .11738 |
| Two windows | Later and omitted city | 14.86 → 24.05 | .8075 | .11396 → .11835 → .11529 | .12097 → .11129 |

The first logistic fit overpredicted high activity (22.4% and 22.0% mean probability in the regional test, versus 15.2% observed). After that result, we tried a second **exploratory** calibration. It fits one slope between zero and one on event log odds centred on the study's fixed 15% base rate. It shrinks extreme probabilities while preserving the event ordering. Neither method sees the outer labels during fitting. The design has seen prior results, so another independent study is needed.

Anchoring improved regional Brier score in six of ten cities for one window and four for two windows. Paired 95% intervals for the pooled change were [−.0133, +.0050] and [−.0067, +.0074]. The regional log losses went from .3798 to .3765 and from .3637 to .3725. Keep the original two-window probability as the reference. Neither probability adjustment has a demonstrated general advantage. The percentile is a separate research readout and carries no automatic outing threshold.

### Reproduce

Use Python 3.14 with the [pinned environment](../phase-1-weather/requirements.txt) and complete the [0.6 archive and training steps](../v0_6/README.md) first. Run these commands from the repository root. The first step refits each outer experiment and requires the original local cloud grids, bundles and tables. The tests use synthetic data.

```sh
python -B -m research.v0_7.calibrate
python -B -m unittest discover -s research/v0_7 -t .
```

Inspect the regional and later CSV and JSON files and the two replay mappings under `local-data/saanjh-0.7/`. The field `probability` denotes the first logistic fit. The second is `anchored`. Raw `event`, original `saanjh` and relative `percentile` are separate fields.

### Camera forecast checkpoint

Before comparing any held-out camera outcomes, 148 forecasts and their controls were saved with the two models. SHA-256 of this local run was `8f03bac34582b138e56a980b86398a9403b65e735c9d9dc13c1b78e7422ac02c`. Regeneration on other systems can change floating point details. Record your own digest before evaluation.

## 0.7 camera model

We matched [NCAR's GFS archive](https://doi.org/10.5065/D65D8PWK) at 0.25° resolution to the sunset direction and the 16 points used by 0.6. Both six-hour cloud blocks come from that day's 12 UTC run. At the decision 45 minutes before sunset the run must be at least eight hours old. We cannot verify actual publication times. Sampled locations are town-level proxies. We assumed SkyPixel filenames use Vancouver time, including recordings of Calgary. Confirm the recorder's clock, sky masks, view direction and exact camera positions before interpreting any site differences.

Use the [SkyPixel snapshot and file layout](../sky_study/README.md) plus the extra Calgary and Tofino folders listed in `outcomes.CAMERAS`. Put the linked Project Sunset report at `local-data/skypixel-audit/days.json`. Use only original camera summaries shared for research. Keep the records, fitted parameters and individual predictions private. Clear reuse rights with the data providers before distributing models or using them in production.

```sh
python -B -m research.v0_7.fetch --fetch
python -B -m research.v0_7.camera_model --freeze
python -B -m research.v0_7.camera_model --evaluate <digest-from-freeze>
```

Each sunset and reference window requires at least 11 of 13 five-minute slots within ±2 minutes, including the centre, and five distinct RGB values. All views at a given site must pass. Red excess is red minus the mean of green and blue, clipped below at zero and divided by 40 plus the brightest channel. Discount dark frames linearly below 100. Average the three strongest readings in ±30 minutes. Give equal weight to this peak and its positive increase over a window centred 90 minutes before sunset. Average across cameras, then rank within each training location.

There were 176 complete training evenings out of 231 scheduled (White Rock 58, Whistler 59 and Calgary 59). Standardize features on training rows. Use ridge regression on those fractional ranks with a fixed penalty of 0.5 times the number of training rows, centred at 0.5 and clipped to [0, 1]. Weather uses 17 cloud features including changes in layer cover and estimates of gaps along the solar path. The hybrid 0.7 adds the two original frozen US indices. Open uses one minus the greatest local layer fraction. Broken uses four times that fraction times its complement. Reverse reruns the fitted hybrid looking 180° away. The reverse Calgary track extends outside the grid.

### How often did forecasts put the warmer evening first?

Of 148 scheduled evenings 129 had valid outcomes. Compare only within a location, skipping equal observed values and scoring tied forecasts at half credit. Each pair reuses evenings. These percentages are **not** independent trials, hit rates for beautiful sunsets or measurements of probability calibration.

| Site | Matched | Unequal pairs | Open | Broken | One window | Two windows | Weather | 0.7 | Reverse | 0.7 Spearman |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tofino, unseen | 25/30 | 234 | 78.2% | 65.8% | 73.9% | 79.5% | 73.5% | 73.5% | 69.2% | .562 |
| White Rock | 25/30 | 290 | 64.1% | 60.3% | 66.9% | 63.8% | 62.4% | 61.0% | 57.2% | .236 |
| Whistler | 27/30 | 75 | 69.3% | 74.7% | 72.0% | 74.7% | 78.7% | 80.0% | 68.0% | .352 |
| Calgary | 24/30 | 23 | 21.7% | 30.4% | 26.1% | 26.1% | 39.1% | 43.5% | — | −.045 |
| Burnaby, different measure | 28/28 | 365 | 69.3% | 68.5% | 58.1% | 63.0% | 62.7% | 62.5% | 60.0% | .340 |

**Do not promote 0.7.** Only three Whistler and one Calgary evening had a positive outcome. Red clipping creates a floor when the average sky remains blue. In Calgary every comparable pair includes that same evening. In Tofino and Burnaby the hybrid trailed both the two-window index and a simple openness measure. Burnaby uses warm area at sunset and has a different scale. Its numbers must stay separate.

## 0.7 follow-up with signed colour change

The first test revealed how often the average sky stays blue. This follow-up keeps the same predictors, ridge penalty, training places and cutoff. It changes what we measure. Inspired by Steven's before-and-after comparison, compute the median signed red excess divided by 40 plus the brightest channel over a ±10 minute window. Compare the sunset median with the mean of the medians one hour before and one hour after. Allow negative values. Each window needs the centre and at least three of five readings. The three windows together need at least five distinct colours. Average all views at a site. The new fit used 181 site-evenings (White Rock 61, Whistler 60 and Calgary 60). No camera measurement enters a weather prediction.

### Fresh dates

We froze 192 forecasts for four locations every other day from December 1, 2025 to March 5, 2026. Only 24 had complete camera readings. The sample is too small and has too many gaps to support a release decision. The table shows agreement on the signed change, within each location.

| Location | Usable out of 48 | One window | Two windows | Original 0.7 | Change 0.7 | Agreement between camera views |
|---|---:|---:|---:|---:|---:|---:|
| Calgary | 7 | 42.9% | 42.9% | 52.4% | 42.9% | One view |
| Tofino | 5 | 80.0% | 80.0% | 70.0% | 80.0% | 30.0% |
| Whistler | 6 | 53.3% | 53.3% | 66.7% | 53.3% | 73.3% |
| White Rock | 6 | 73.3% | 73.3% | 93.3% | 80.0% | 77.8% |

### Two additional cameras, unchanged fits

After observing the winter gaps, we identified two longer archives by coverage and their coordinates in Steven's settings. We reused both frozen models. We evaluated 30 autumn and 48 winter dates per airport, all later than training. The dates overlap the earlier evaluations. The cameras were held out, but both are in regions near training locations. They cannot establish transfer to a new country.

| Camera | Matched | Open | Broken | One window | Two windows | Original 0.7 | Change with weather alone | Change 0.7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Springbank (CYBW) | 61/78 | 61.4% | 56.2% | 65.0% | 63.6% | 62.0% | 65.6% | 66.0% |
| Vancouver (CYVR) | 61/78 | 54.9% | 58.5% | 58.3% | 60.3% | 61.1% | 60.7% | 60.3% |
| Equal weight | 122/156 | 58.1% | 57.3% | 61.7% | 61.9% | 61.6% | 63.1% | 63.1% |

Each airport had 61 distinct outcomes, or 1,830 unequal pairs. The change model's Spearman correlations were .444 and .319. Using 2,000 paired seven-day block resamples shared across both cameras, the 95% interval for its agreement gain was −1.9 to +4.3 percentage points versus two windows, −2.4 to +4.8 versus original 0.7 and +1.8 to +8.5 versus openness. These intervals condition on the fitted models, coverage and chosen locations. Adding the US models to the new weather-only fit changed mean agreement by just 0.03 percentage points. On the original clipped warmth measure, two windows beat the change model at Springbank (81.9% versus 66.1%, just 177 comparable pairs). The order reversed at Vancouver (60.9% versus 62.6%, 867 pairs). Both outcomes are sensitive to camera exposure, crop, recording times and whether the sky fills the frame.

**Decision.** Keep all variants in research. On held-out cameras the difference from 0.6 is inconclusive. Test the weather-only change predictor alongside two windows on consecutive new dates. Collect blind human comparisons including dull evenings, measure agreement among observers and record forecasts before sunset. Keep a separate untouched Indian evaluation set. Do not turn either colour measure into a beauty score by stretching the scale.

### Reproduce the follow-up

Add the two original airport folders in `outcomes.AIRPORTS` under the same SkyPixel images directory. Substitute the digest printed at each freeze step. The airport command reuses the two earlier fits without training. The final command reads an already cached [Indian forecast](../v0_6/README.md) from the 00 UTC run with a three-hour decision lead. Its six-hour means approximate the training inputs. Use `--manifest` instead of `--days` for a list of day and optional snapshot path entries under local-data. The optional snapshot column reproduces the previous single-instant comparison. The block comparison uses the same archived run for all models.

```sh
python -B -m research.v0_7.fetch --fetch --winter
python -B -m research.v0_7.winter --freeze <original-digest>
python -B -m research.v0_7.winter --evaluate <winter-digest>
python -B -m research.v0_7.winter --airports --freeze <winter-digest>
python -B -m research.v0_7.winter --airports --evaluate <airport-digest>
python -B -m research.v0_7.diagnose <site> <winter-digest> --days <YYYY-MM-DD>
```

Local SHA-256 checkpoints for the winter and airport forecasts were `179bb222c78f42964593fda403c7193fa3ae1b9f54af09c0326d73224de9e0f2` and `e68fa3bca294fe7f8e13ef016e2ec1329377f252840ee4ae1c021f6c162dcc17`. The diagnostics never feed back into fitting or scoring.
