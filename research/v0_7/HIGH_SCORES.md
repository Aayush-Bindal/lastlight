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
