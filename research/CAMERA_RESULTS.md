# Can we trust a photo judge to grade the forecast?

**Decision on 14 December 2026. Use the CLIP judge for the next blind review.** It agreed with Brown's human preferences on 73.0% of sunrise/sunset comparisons, up from 58.5% with the previous judge. Keep the public forecast unchanged. We still need human ratings of sunset skies in the camera pilot.

[Image model and source](phase-2-images/README.md) · [Camera study and volunteer instructions](phase-3-cameras/README.md) · [Earlier weather benchmark](EXPERIMENTS.md)

## Standalone photo ratings across different viewpoints

The new photo judge estimates a 0–100 whole-scene rating and flags likely extremes. We kept the previous CLIP ranker for fixed-camera sequences. It won 73.0% of same-camera comparisons against 69.6% for the new model. Neither photo score enters the weather forecast.

We evaluated 440 Brown twilight photos from 75 cameras, including cameras with just one twilight photo. Each test camera was excluded from both training and score calibration. This is a development comparison. We explored multiple models on these folds and have already inspected the competition benchmarks. The final design still needs validation on fresh evenings.

| Across cameras | Previous CLIP with a fitted scale | New photo judge |
|---|---:|---:|
| Mean absolute error on a 100-point scale | 18.97 | 17.36 |
| Spearman rank correlation | 0.475 | 0.585 |
| Very poor vs other photos, ROC AUC | 0.714 | 0.757 |
| Exceptional vs other photos, ROC AUC | 0.806 | 0.828 |
| Very poor, average precision | 0.306 | 0.360 |
| Exceptional, average precision | 0.427 | 0.414 |

A paired bootstrap resampling entire cameras 2,000 times estimated a reduction in mean absolute error of 0.42–2.83 points at 95% confidence, conditional on fixed predictions. This interval omits model selection uncertainty. Average precision for exceptional images fell slightly, so the highest-scoring picks remain a weakness.

| Predicted band | Photos | Average human rating | Humans rated 20 or lower | Humans rated 80 or higher |
|---|---:|---:|---:|---:|
| Very poor | 28 | 23.0 | 14 | 0 |
| Muted | 79 | 33.3 | 22 | 0 |
| Ordinary | 203 | 48.3 | 30 | 22 |
| Beautiful | 68 | 61.6 | 3 | 14 |
| Exceptional | 62 | 75.0 | 0 | 27 |

Using 20 and 80 as hard cutoffs on predicted means caught just 3 of the 69 lowest-rated and 2 of the 63 highest-rated photos. The [separate estimates for each extreme](phase-2-images/README.md#reading-a-single-photograph) found 14 and 27 respectively, at the cost of 14 and 35 false flags. The bands are for screening. They refer to Brown's mixed sunrise and sunset scenes.

### Competition checks

Neither contest contributed training examples. We used the same normalized CLIP features and JPEG preprocessing for both judges. The results show agreement on unequal human-score pairs. Each pair contributes equally within a row.

| Photo selection | Pairs | Previous CLIP | New photo judge |
|---|---:|---:|---:|
| 39 likely sunsets identified by title | 741 | 65.6% | 68.4% |
| 165 matched sunrise or sunset entries, including those 39 | 13,528 | 65.3% | 67.6% |
| 103 city twilight thumbnails | 3,520 | 62.0% | 64.0% |

The first two rows use [DPChallenge 959](https://www.dpchallenge.com/challenge_results.php?CHALLENGE_ID=959) and [AVA](https://huggingface.co/datasets/TPagent/AVA). The sunset subset received 6,193 votes. The new judge recovered three of the five lowest-rated sunsets but none of the voters' five favorites. Of these 39, it flagged 27 as exceptional and 14 predictions exceeded the range seen during calibration. Polished competition photos can score much higher than webcam scenes. Avoid interpreting these flags as contest placements. The [Wikimedia results](https://commons.wikimedia.org/wiki/Commons:Photo_challenge/2021_-_December_-_Cities_at_dusk_and_dawn/Voting/Result) listed 104 supported entries from 145 submissions. One thumbnail was too small. We compared star points without the support tie-break.

## Phase 2 · Human preferences on unseen cameras

We matched all 8,571 annotations to original images in [Brown's Transient Attributes dataset](http://transattr.cs.brown.edu/). We removed 29 images with insufficient confident beauty votes and eight repeated fingerprints. We used 8,534 frames from 101 cameras. For each test camera, we excluded its entire sequence when fitting the judges. We cannot verify whether pretrained models had seen these images.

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
| [LAION V1 ViT-B/32](https://github.com/LAION-AI/aesthetic-predictor) | 58.7% | 53.0% | 59.5% |
| [NIMA MobileNet](https://github.com/idealo/image-quality-assessment) | 55.3% | 57.0% | 61.7% |
| **Saanjh CLIP judge** | **70.0%** | **73.0%** | **80.4%** |

The new judge uses the same frozen CLIP vectors as LAION. We trained our own ranking weights on differences in human beauty ratings within each camera, giving extra weight to twilight scenes. LAION and NIMA served only as benchmarks.

The sunrise/sunset subset had 440 frames. Resampling cameras 2,000 times gave a 95% interval of 67.2–78.8% for the new judge. Its gain over the original upper crop was 14.4 percentage points using unrounded scores, with a paired 95% interval of +6.8 to +23.2 points. The paired intervals against LAION and NIMA were +10.3 to +29.9 and +8.2 to +25.0 points respectively. These intervals hold fitted predictions fixed.

The advantage over the original judge held in each of the five folds. Counting every pair equally yielded 70.4% versus 61.8%. Restricting the comparison to 36 cameras with at least ten pairs each yielded 71.6% versus 60.2% with equal camera weights. These are follow-up checks on the same images. The judge can still use scenery and exposure. The results cannot establish how well it ranks evening skies in India.

## Phase 3 · Agreement between two models

We reconstructed forecasts for all 62 site-days using archived GFS weather, with no camera images in the forecasting step. Both directions used 1,333 matching Stanford training rows dated through 30 April 2016. We dropped 148 rows where the opposite track exceeded the grid. The archive supported one cycle for all three leads. The study cannot compare lead times.

We retrieved 177 distinct [NPS camera frames](https://www.nps.gov/features/ard/webcams/) across 59 complete evenings. Sequoia lacked eligible frames on May 24, 28 and 29. Excluding both May 18 scouting views left 57 evenings. No missing sky was counted as dull.

| Agreement with the new judge's median frame score | Yosemite, 30 evenings | Sequoia, 27 evenings |
|---|---:|---:|
| Local cloud classifier | 59.4% | 59.8% |
| Sunward classifier | 54.0% | 57.0% |
| Opposite-direction classifier | 56.3% | 61.5% |
| Sunward ranker | 62.4% | 63.5% |
| Original image judge | 62.1% | 55.3% |
| LAION | 67.6% | 74.4% |
| NIMA | 61.4% | 58.7% |

The forecast snapshot stayed fixed. The sunward ranker agreed most often with the new judge among weather models, yet the opposite-direction classifier beat the sunward classifier at both sites. None of these percentages measure forecast accuracy. The upcoming blind comparison will score each model against people independently.

### Earlier pilot with the original upper-crop judge

| Agreement with the original median image score | Yosemite, 30 evenings | Sequoia, 27 evenings |
|---|---:|---:|
| Local cloud classifier | 49.1% | 53.8% |
| Sunward classifier | 40.5% | 49.9% |
| Opposite-direction classifier | 44.6% | 52.1% |
| Sunward ranker | 42.9% | 55.8% |

The 435 and 351 pairs respectively reuse the same evenings. Chance is 50%. The sunward classifier agreed with the peak image score on 29.2% and 51.6% of pairs. For the last ten calendar days, agreement with the median was 37.8% and 33.3%, based on just ten and seven evenings. These comparisons offer no clear support for using model agreement as a measure of forecast quality.

In an exploratory check, the median image score's Spearman correlation with brightness was −0.44 at Yosemite and +0.31 at Sequoia. Its correlation with the lower-crop score was +0.13 and +0.58. Camera framing, exposure, scenery, weather and sampling could all contribute. The models alone cannot tell us which side was wrong.

## Independent check still needed

Five local review packs contain 12, 12, 11, 11 and 11 evenings. Each shows the three frames in sequence without site, forecast, predicted score or date in the interface. No volunteer ratings have been collected in this run. Aim for at least three independent judgments per evening, with extra reviews for skipped views. Compare the weather methods and image judge separately against the human medians, checking rater agreement first. Keep these pilot results separate from a future test in India.
