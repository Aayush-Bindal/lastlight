# Can we trust a photo judge to grade the forecast?

**Decision on 14 December 2026. Keep the image judge experimental.** It showed some agreement with people in Brown's study but no reliable advantage over a simple colour measurement on sunrise and sunset frames. This makes it unsuitable for automatically correcting the public forecast. The next evidence should come from blind human ratings of the same evenings.

[Image model and source](phase-2-images/README.md) · [Camera study and volunteer instructions](phase-3-cameras/README.md) · [Earlier weather benchmark](EXPERIMENTS.md)

## Phase 2 · Human preferences on unseen cameras

We matched all 8,571 annotations to original images in [Brown's Transient Attributes dataset](http://transattr.cs.brown.edu/). We removed 29 images with insufficient confident beauty votes and eight repeated fingerprints. We used 8,534 frames from 101 cameras. Every evaluation prediction came from a model that had never trained on that camera ID.

The table shows how often the method preferred the image with the higher human beauty score, comparing two images from the same camera and giving each camera equal weight. Brown rated entire scenes. Its sunrise/sunset label combines both times of day.

| Held-out comparison | All scenes | Sunrise/sunset | Sunrise/sunset with beauty gap above 0.15 |
|---|---:|---:|---:|
| Cameras with eligible pairs | 101 | 62 | 49 |
| Unequal pairs | 322,724 | 1,632 | 880 |
| Warm pixels | 55.7% | 53.6% | 58.3% |
| Saturation | 62.5% | 58.2% | 62.6% |
| Upper crop, linear model | 63.9% | 58.0% | 65.5% |
| Upper crop, CatBoost judge | 64.1% | 58.5% | 65.9% |
| Lower crop, same CatBoost settings | 65.7% | 61.9% | 65.8% |

The sunrise/sunset subset had 440 frames. Its judge agreement was 58.5% with a 95% camera bootstrap interval of 51.3–65.2%. The paired difference against saturation ranged from −7.2 to +7.0 percentage points. The lower crop did at least as well by point estimate. The difference is uncertain, and the crops are imperfect proxies for sky and landscape. Neither finding establishes that the model has isolated sky beauty.

## Phase 3 · Agreement between two models

We reconstructed forecasts for all 62 site-days using archived GFS weather, with no camera images in the forecasting step. Both directions used 1,333 matching Stanford training rows dated through 30 April 2016. We dropped 148 rows where the opposite track exceeded the grid. The archive supported one cycle for all three leads. The study cannot compare lead times.

We retrieved 177 distinct [NPS camera frames](https://www.nps.gov/features/ard/webcams/) across 59 complete evenings. Sequoia lacked eligible frames on May 24, 28 and 29. Excluding both May 18 scouting views left 57 evenings. No missing sky was counted as dull.

| How often did the forecast and median image score rank a pair the same way? | Yosemite, 30 evenings | Sequoia, 27 evenings |
|---|---:|---:|
| Local cloud classifier | 49.1% | 53.8% |
| Sunward classifier | 40.5% | 49.9% |
| Opposite-direction classifier | 44.6% | 52.1% |
| Sunward ranker | 42.9% | 55.8% |

The 435 and 351 pairs respectively reuse the same evenings. Chance is 50%. The sunward classifier agreed with the peak image score on 29.2% and 51.6% of pairs. For the last ten calendar days, agreement with the median was 37.8% and 33.3%, based on just ten and seven evenings. These comparisons offer no clear support for using model agreement as a measure of forecast quality.

In an exploratory check, the median image score's Spearman correlation with brightness was −0.44 at Yosemite and +0.31 at Sequoia. Its correlation with the lower-crop score was +0.13 and +0.58. Camera framing, exposure, scenery, weather and sampling could all contribute. The models alone cannot tell us which side was wrong.

## Independent check still needed

Five local review packs contain 12, 12, 11, 11 and 11 evenings. Each shows the three frames in sequence without site, forecast, predicted score or date in the interface. No volunteer ratings have been collected in this run. Aim for at least three independent judgments per evening, with extra reviews for skipped views. Compare the weather methods and image judge separately against the human medians, checking rater agreement first. Keep these pilot results separate from a future test in India.
