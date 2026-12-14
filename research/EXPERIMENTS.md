# Phase 1 results · 14 December 2026

[Reproduction and data sources](phase-1-weather/README.md) · [Decisions](DECISIONS.md)

**Question.** Can weather alone rank high-interest sunset evenings in a city? Stanford supplies 1,791 city-days in ten US cities from 1 November 2015 through 31 May 2016, on 180 distinct dates. There are 270 positives. Every row has both weather sources. The target is adjusted posting activity. Direct ratings of the sky would answer a different question.

## Two tests

1. Train on 60 distinct dates, predict the next 30, expand training by 30 and repeat for four rounds. All cities use the same date cutoffs. The evaluation contains 1,191 rows and 196 positives. The dates have gaps. These are blocks of observed dates.
2. Hold out one city at a time and train on the other nine. This tests transfer to another US city with overlapping dates. It covers all 1,791 rows.

The clearer-sky rule ranks by decreasing local clear fraction. Local layers uses regularized logistic regression on the four local cloud fractions. Logistic uses all inputs, while the additive model fits quadratic spline terms with four knots. Local CatBoost uses local weather and solar azimuth. Full CatBoost adds all sunward measurements. Both use 85 trees, depth four, learning rate 0.06 and seed 42. The ranker fits continuous Stanford residuals with CatBoost QueryRMSE grouped by city. All transforms and models fit inside each training fold.

| Method | Later GFS AUC | GFS precision | Unseen city GFS AUC | Later ERA5 AUC | ERA5 precision | Unseen city ERA5 AUC |
|---|---:|---:|---:|---:|---:|---:|
| Clearer sky | .601 | 19.4% | .549 | .602 | 24.7% | .569 |
| Local layers | .692 | 28.1% | .697 | .755 | 35.0% | .762 |
| Logistic | .722 | 34.8% | .748 | .784 | 41.4% | .800 |
| Additive | .736 | 37.7% | .759 | .801 | 44.0% | .801 |
| Local CatBoost | .699 | 33.3% | .724 | .747 | 38.9% | .798 |
| Full CatBoost | .741 | 40.6% | .772 | .793 | 44.0% | .812 |
| Ranker | .748 | 36.0% | .768 | .791 | 39.0% | .811 |

Precision columns refer to later dates. Each city and fold selects the top 15% with fractional credit at the boundary, shared evenly across ties. This is a retrospective selection budget. Real visitors cannot know the rest of the month's predictions. AUC gives half credit for a tie between a positive and a negative. Average metrics over valid folds per city, then weight cities equally. Three final folds had zero positives in Los Angeles, San Diego and San Francisco. They count for precision and Brier error, leaving 37 of 40 groups for AUC and recall.

## What the extra cloud measurements contributed

The matched CatBoost comparison was added after seeing the initial results. On later GFS dates, the AUC difference was +0.042 with a paired 95% interval of +0.014 to +0.073. For held-out cities it was +0.047 (+0.022 to +0.071). With ERA5 the differences were +0.046 (+0.026 to +0.067) and +0.014 (−0.002 to +0.031). The last comparison remains uncertain.

Intervals use 1,000 paired draws of seven-day blocks starting on the first evaluation date, jointly across cities. Fitted predictions stay fixed. The statistic drops groups without both outcomes in a draw. These are sensitivity checks on this sample, with no correction for exploring multiple models. Independent dates and sites are needed to confirm the gain.

- **Geography matters.** Forward GFS AUC improved in nine cities, from .735 to .870 in Boston but only .847 to .853 in Seattle. New York fell from .797 to .768. Full CatBoost remained weak in Miami (.596) and Los Angeles (.613).
- **High scores need caution.** Of the 18 forward GFS CatBoost predictions between 60% and 70%, only six were positive. Just one prediction exceeded 70%. Across all bins, the mean city and fold Brier error was .1253. Do not present these model outputs as a visitor's chance of seeing a beautiful sunset.
- **The model still misses events.** Full CatBoost recovered 38.4% of positives at the 15% selection budget. A high rank can be useful even though most positives fall outside that narrow selection.
- **Cloud arrangement deserves further testing.** Near and distant low cloud cover had the largest fitted GFS CatBoost importance values. The experiment adds several features together. It does not isolate a causal effect or prove that the sunward direction beats an equally large set of points in another direction.

An early draft extracted the wrong day in multiday ERA5 batches. Those runs were discarded. The corrected extractor checks the UTC timestamp of every value, and a regression test exercises both day rollover and repeated hour numbers. No previous Saanjh score enters training or evaluation.
