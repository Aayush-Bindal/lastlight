# Saanjh · activity calibration and camera colour prediction

All work here runs offline. No scoring rule, alert or release threshold in the website changes. Keep third-party files, predictions, receipts and weights in ignored `local-data/`. Only load trusted local bundles. No Patiala date, observation, score threshold or rating is used to fit, calibrate or select a model. Never interpret a Canadian camera rank or US posting probability as someone's likelihood of enjoying an Indian sunset.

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
