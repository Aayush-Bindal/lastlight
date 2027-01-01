# How much should we trust a high v0.6 percentile?

**Research only.** Keep the original percentile available and show the adjusted index separately. It is useful for testing a more conservative scale. Retaining 80 as an alert threshold costs too many true positives in some tests. Neither number predicts the probability that a person will enjoy the sunset.

## What changed

A forecast at the 90th percentile outranked 90% of reference forecasts. It can still reflect limited evidence. Each v0.6 variant already contains two estimates, one for unusually high posting activity and one for relative posting activity. Their mean is the original index. We reduce the percentile only where it exceeds this index.

```text
adjusted = percentile − weight × max(0, percentile − original index)
```

For each fit, the reference is made from predictions on subsequent dates the underlying models did not train on. Use the midrank of each index, interpolate between observations, and never re-rank the evening using the test batch. The training target is the within-city rank of the measured Stanford posting residual among those same reference rows. Fit the weight in [0, 1] by least squares. This produces a monotone curve. The correction depends on how far the percentile stretches the index. It can leave a low score unchanged and preserves the ordering of the original index, subject to ties.

We chose **80** as a high call and a **two-thirds** retention floor on the fitting rows. For each previously correct high call, compute the largest weight that still gives that forecast at least 80. Limit the fitted weight to the highest value keeping at least two-thirds of these hits. This is a modelling choice, not a guarantee on new data. We kept an unconstrained fit and a ten-point subtraction with a zero floor as comparisons only. We made no changes to the original event probability, weather training, alert rules or website.

## Testing on Stanford

All 1,791 city-days appear in the city holdout. The protocols overlap. The 891 forward rows are three successive 30-date blocks after the first 90 observed dates. Use earlier out-of-time predictions only for the reference. The regional and later test withholds an entire city and evaluates the last 60 observed dates there. Its 591 forecasts reproduce the earlier percentile calculation before any adjustment. The city-only test allows dates to overlap across different cities. For both spatial protocols, rebuild the calibration predictions without the test city in either training stage. There are 80 inner v0.6 ensemble fits across two variants, ten cities and four time windows.

Evaluate score error against the measured within-city rank of the posting residual among that protocol's test dates. A high call counts as correct if the study's published high-activity flag is positive. This label uses the full Stanford study period and the project has seen the benchmark before. It is a proxy with limited independence. All values below are pooled by evening. Errors are in points out of 100 and arrows go from the old percentile to the adjustment.

| Variant | Test | Mean absolute error | Flat cut error | False highs | Correct highs | Scores ≥90 |
|---|---|---:|---:|---:|---:|---:|
| Single | Omitted city and later | 22.00 → 20.79 | 21.57 | 88 → 42 | 47 → 23 | 56 → 29 |
| Single | Omitted city | 22.86 → 22.24 | 24.57 | 198 → 115 | 131 → 83 | 166 → 19 |
| Single | Later | 21.78 → 20.65 | 21.65 | 131 → 72 | 75 → 46 | 100 → 36 |
| Two windows | Omitted city and later | 21.86 → 20.47 | 21.13 | 85 → 46 | 44 → 29 | 63 → 14 |
| Two windows | Omitted city | 22.87 → 22.10 | 24.20 | 243 → 140 | 140 → 103 | 194 → 55 |
| Two windows | Later | 21.26 → 20.11 | 21.12 | 130 → 81 | 74 → 54 | 117 → 26 |

On the strictest test, 90 evenings were positive. Single-window precision at 80 barely moved (34.8% to 35.4%) as recall fell from 52.2% to 25.6%. Two-window precision rose from 34.1% to 38.7% as recall fell from 48.9% to 32.2%. This is a trade-off in where to put the cutoff. The two-thirds floor did not carry over to this test. The paired 95% intervals on mean absolute error change were [−2.41, −0.07] and [−2.58, −0.26] points, using 2,000 seven-day resamples shared by date across cities with forecasts fixed.

After testing, fit the two separate replay curves on all 1,191 expanding-window forecasts each. The fitted weights were 0.19374 and 0.19348, versus 0.42001 and 0.38540 with no retention requirement. The weight acts on the gap only. No Patiala observation enters training or model selection. Local mapping SHA-256 was `09da23cc71ab09f0444e14aeaa573018fb15a7a75150f98490b7dc17dbc5c4cc`.

## Reproduce

Use the [same environment and local inputs](README.md) as the v0.6 calibration. Run the original calibration first. Run the following from the repository root. Rebuild the ignored inner CSV cache if base forecasts change. Outputs under `local-data/saanjh-0.7/adjusted/` include every 70, 80 and 90 cutoff, false highs on below-median outcomes, the unrestricted model, and both comparison scales.

```sh
python -B -m research.v0_7.oof
python -B -m research.v0_7.high_scores
python -B -m unittest discover -s research/v0_7 -t .
```

For the original Indian replay, append `--adjust <mapping-digest>` to the [diagnostic command](README.md#reproduce-the-follow-up). This writes a separate `diagnostic-adjusted.csv`. It retains the raw indices and checks the percentile against the previous run. The two six-hour inputs and an optional single-instant snapshot have separate columns. Existing forecasts stay available.

## Full-season camera check

After fixing the US mappings, we saved both forecasts for all ten locations on all 353 days from 2 May 2025 through 19 April 2026. All 706 GFS grids were available after retries. Measure the [signed change in sky colour](README.md#07-follow-up-with-signed-colour-change) using the same three windows as the earlier camera study. Each site uses its own full-season observed ranks for evaluation only. The top 15% are the positive class. This identifies unusually large shifts towards red for that camera, not necessarily beautiful skies. Missing or stalled readings excluded 1,452 of 3,530 site-evenings. No missing colour was filled with weather data.

Four extra camera locations had not been in the earlier v0.7 study. The locations use approximate reference points at [Departure Bay](https://geonames.nrcan.gc.ca/search-place-names/unique?id=JAZXV&wbdisable=true), [Deep Cove](https://geonames.nrcan.gc.ca/search-place-names/unique?id=JAXQN), [Mount Seymour](https://geonames.nrcan.gc.ca/search-place-names/unique?id=JBBIF&wbdisable=true) and [Canmore](https://www.explorecanmore.ca/plan-your-trip/about-canmore/). Exact camera positions, view direction, colour processing and recorder time still need confirmation. Some locations can share weather cells. Treat the sites as correlated.

| Sample | Evenings | Model | Error, percentile → adjusted | Flat cut error | False highs | Correct highs |
|---|---:|---|---:|---:|---:|---:|
| All ten sites | 2,078 | Single | 28.48 → 28.50 | 32.37 | 98 → 51 | 21 → 8 |
| All ten sites | 2,078 | Two windows | 29.07 → 29.01 | 32.94 | 135 → 65 | 29 → 16 |
| Four extra sites | 780 | Single | 29.04 → 29.05 | 32.76 | 33 → 16 | 7 → 2 |
| Four extra sites | 780 | Two windows | 29.92 → 29.88 | 33.71 | 42 → 27 | 9 → 5 |
| Additional dates | 1,078 | Single | 28.93 → 28.95 | 32.95 | 55 → 32 | 13 → 3 |
| Additional dates | 1,078 | Two windows | 29.46 → 29.33 | 33.30 | 71 → 37 | 15 → 7 |

The last four rows describe overlapping subsets of the first two. Additional dates exclude dates in the original Canadian grids. On the full season, paired 95% intervals for mean error changes were [−0.28, +0.34] and [−0.35, +0.25] points. There was no clear advantage over the previous scale. Single-window scores were already low on average (32.5 against a within-site average rank of 50). Only 119 evenings scored 80+ initially. The adjustment reduced that to 59. Calibration of US posting activity does not transfer cleanly to Canadian colour.

Two separate checks used different targets and stay separate from the ten-site results.

* On 28 Burnaby evenings using warm area, neither original model ever gave 80+. Mean absolute error rose from 43.70 to 43.88 for one window and from 42.86 to 42.96 for two.
* On 57 [Yosemite and Sequoia evenings](../v0_6/README.md#external-checks) using the image judge's median score, single-window error fell from 28.04 to 26.11, with two of three hits retained. Two-window error fell from 27.95 to 26.28, retaining all three. The models and calibration references for this check predate May 2016. Neither set contains direct ratings of forecast quality from people.

### When the other window agrees

After seeing the recall loss, we tested gradually returning some of the discount if the other model's original percentile exceeded 80. At 90, return half. At 100, return it all. This is an exploratory comparison on the same benchmarks. The models share inputs and their agreement is not independent evidence.

On the omitted-city and later test, the single-window variant recovered six hits at a cost of six extra false calls (29 hits, 48 false). The two-window variant recovered four hits at a cost of five false calls (33 hits, 51 false). On the full camera season it recovered three single-window and two two-window hits, with seven and nine extra false calls. It increased mean absolute error relative to the simpler adjustment on both studies. Keep this check outside the replay scores.

**Decision.** Use the adjusted score as an optional research comparison only. A flat reduction removed every 90+ score by construction and hurt camera error. The adjusted score still allowed 90+ and reduced the high tail. Its absolute error improved on the activity data. It missed too many useful evenings to justify the same cutoff on a public website. Evaluate high calls with prospectively collected Indian ratings before changing any display or advice threshold.

### Camera reproduction

Prepare the [SkyPixel and Burnaby records](README.md#07-camera-model), the full `outcomes.VIEWS` set of original SkyPixel camera folders, and the [0.6 pilot](../v0_6/README.md#reproduce-from-the-repository-root). Reuse the original `fetch --fetch` grids for Burnaby and add the season below. Never add third-party data, per-evening scores or local mappings to Git.

```sh
python -B -m research.v0_7.fetch --fetch --season
python -B -m research.v0_7.season --freeze <mapping-digest>
python -B -m research.v0_7.season --evaluate <forecast-digest>
python -B -m research.v0_7.support
```

The frozen local forecast digest was `c93d312c5fa4eb6a91dee9b12e7c2f031ecc2b587d972c812469e7e34552be11`. The camera commands save the reports as `external.json` and `support.json` in the adjusted output directory. The freeze step uses weather forecasts and historical US calibration data. Evaluation verifies the saved digest before matching camera records.

## Private website feedback

Run this optional check from the linked repository with the [research dependencies](README.md#reproduce), the trusted local single-window bundle, the frozen activity mapping and the root [storage and image dependencies](../../requirements.txt) in the same Python environment. Use the mapping digest printed by the high-score study. Only the private storage read needs a network connection. The research comparison runs on demand and leaves the daily production report unchanged.

```sh
vercel env run -e production -- python -B -m research.v0_7.visitors --evaluate <mapping-digest>
```

* Read the latest shared revision per contribution. Require explicit rating consent on the stored record. Revalidate each submission with the existing importer in a separate in-memory database. Discard invalid submissions. Include ratings without saved forecasts in counts only for the weather study.
* For each rating take the last saved live forecast strictly before sunset. Require all 16 GFS samples. The comparison uses the score stored at the time of issue (v0.4 or v0.5), the v0.6 percentile and the adjusted score on identical inputs. A sunset snapshot is an approximation to the single-window training input. It cannot reproduce both six-hour means. The short twilight frames do not fill that gap.
* Use `v05` for the standard model comparison. It uses v0.5 where issued and recomputes v0.5 on saved v0.4 weather elsewhere. The historical `issued` column can mix versions. Both v0.6 scores are reconstructed from saved inputs. The website does not record whether the visitor saw v0.6.
* `comparison_at_65` compares standard v0.5 and adjusted v0.6 at the standard promising score. `issued_v05_only_at_65` restricts this to evenings whose selected forecast used v0.5. The cutoff is illustrative for v0.6. These counts compare scores alone, while actual advice also considers timing and disagreement. Retain `comparison_at_80` for the earlier high-score study.
* Count an eligible location and date once. Use a majority of 4–5 versus 1–3 stars among eligible contributions, exclude ties and use the latest eligible forecast. At 80, count correct high calls, false high calls and worthwhile evenings below the threshold. AUC measures whether worthwhile evenings outrank ordinary ones, with half credit for ties. A single pair can only give 0, 0.5 or 1 and cannot establish accuracy. Repeated submissions from different browsers are possible.
* Only when the same valid revision has explicit photo consent, read its matching private JPEG. Measure warm pixel fraction and mean saturation in the upper three quarters, skipping very dark pixels. Use within-evening medians and majority votes to test whether these features agree with ratings, even when a weather forecast is unavailable. Check photo coverage separately. An absent, unreadable or very dark photo never invalidates a rating. Photos and sky answers never enter weather prediction.

Keep `local-data/saanjh-0.7/adjusted/visitors.json` and console results private. The file contains aggregate counts and metrics only. The command never writes an image, identifier, location or individual rating to disk and never writes to the store. No visitor data changes any fitted parameter. If used for fitting later, reserve a fresh time period and hold out whole locations before measuring improvement.
