# Saanjh research checkpoints

## Phase 1 · Stanford weather study

Start with the [corrected results](EXPERIMENTS.md), [decisions](DECISIONS.md) and [reproduction instructions](phase-1-weather/README.md). The first ERA5 run below is superseded.

- Verified 1,791 city-day labels and 150 cached ERA5 batches. The publication proxy has 270 positives.
- Found the 2015–16 GFS archive. Testing historical six-hour cloud layers separately from ERA5. No live changes.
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

## Phases 2 and 3 · Image ranking and camera pilot

- 21:05 IST · Phases 2 and 3 started after verifying main at a5e0c32. Brown annotations are cached. Downloading the 1,846,568,960-byte original archive. Checking NPS timestamps for Yosemite and Sequoia.
- 21:07 IST · Confirmed NPS public 15-minute JPEG archive and daylight-time field for May 2016. Camera views have different amounts of sky. Keep usability flags independent of weather scores.
- Camera pilot fixed to both sites for May 2016, three frames per evening. Pilots on May 18 seen during selection. Keep this date out of comparisons.
- 21:09 IST · Image-only ranking and five-fold held-camera evaluation written. Upper-crop ranker is primary. Compare against saturation, warmth, ridge and matched lower crop before interpreting.
- 21:10 IST · Freezing May GFS predictions before pairing them. Restrict training to pre-May dates with both sunward and opposite tracks in bounds. All three decision times share the same 12 UTC cycle.
- 21:11 IST · Matched 1,333 pre-May rows. Stored all 62 forecasts under local-data/camera-study/forecast.json. The pairing step checks a fixed digest and excludes the two scouting sequences.
- 21:13 IST · NPS matched 33 evenings so far. Local blinded sessions use five balanced packs with skip and anonymous ratings export. No volunteer answers or model outputs are embedded.
- 21:14 IST · Added tests for image-only inference, ties, clock offsets, frame matching and anonymous rating import. All model inputs exclude volunteer labels and weather-derived photo features.
- 21:15 IST · Eight new unit tests passed. 44 of 62 camera sequences collected. Rechecking sealed prediction digest after formatting. Brown archive download still in progress.
- 21:16 IST · Reconstructed forecasts reproduced the pinned digest. Documented study sources, timestamp conventions, withheld dates and volunteer protocol in both phase READMEs.
- 21:17 IST · Brown archive complete and pinned. All 177 camera frames have distinct hashes. Sequoia has gaps May 24, 28 and 29, yielding 57 unscouted sequences for evaluation.
- 21:19 IST · Matched all 8,571 IDs and used 8,534 unique eligible images. Brown twilight agreement 58.5%. Camera agreement with the primary forecast 40.5% and 49.9%. Rechecking image associations without changing the model.
- 21:21 IST · Results recorded in CAMERA_RESULTS.md. Nine new tests, 64 existing tests, 480 parity cases, scenario checks, standalone verification and five review packs passed. Zero human ratings. No public score change.
