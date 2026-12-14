# Phase 1 · Stanford weather study

Start with the [corrected results](EXPERIMENTS.md), [decisions](DECISIONS.md) and [reproduction instructions](phase-1-weather/README.md). The first ERA5 run below is superseded.

- Verified 1,791 city-day labels and 150 cached ERA5 batches. The publication proxy has 270 positives.
- Found the 2015–16 GFS archive. Testing historical six-hour cloud layers separately from ERA5. No live changes.
- Resume with the Phase 1 README. Subsequent phases await review.
- ERA5 feature extraction verified on 1,791 rows. GFS 12 UTC runs use six-hour cloud averages. NCAR throttled concurrent requests, switched to serial cached downloads.
- Initial ERA5 models fitted. This run was later discarded because of incorrect indexing within multiday batches.
- ERA5 dashboard and models saved locally. Study tests and repository checks passed. Archive checkpoint in local-data/weather-study/status.txt during collection. Re-run archive.py after interruption to repair short responses.
- Resumed 20:07 IST. All 360 regional files arrived. Retrying 20 truncated subsets, 11 repaired so far. Check all bounds, then train GFS.
- All 360 subsets repaired. Running the GFS benchmark and reviewing the time split.
- Discard first ERA run. Fixed multiday indexing and added exact timestamp validation. Rerunning both sources with strict feature lists and two baseline comparisons.
- Both corrected runs complete. GFS rank 0.7482 AUC, ERA5 additive 0.8014 AUC. Six study tests pass. Next check the value of the sunward features with the learning algorithm held fixed.
- Regression test covers midnight interpolation and second-day lookups. Added independent archive, model reload and prediction checks in verify.py.
- All archives and both model bundles verified. Matched CatBoost future GFS AUC gain +0.0420 with the sunward corridor. All four dashboard views and repository checks passed.
- Added paired AUC unit test and rechecking every published metric from saved predictions with full floating-point precision.
- Reproduction notes and experiment record written. Verified the city breakdown and overconfidence on 18 forecasts in the 60 to 70 percent bin.
- Phase 1 training and numerical verification repeated successfully. Seven study tests passed. No site or deployment changes. Next phase is an independent Brown image judge after review.
