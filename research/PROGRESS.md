# Saanjh research checkpoints

## January 2027 · Investigation before another fit

The site now shows only v0.5. The adjusted v0.6 comparison lives in `research/v0_6/` for reproducing the earlier experiments. The next task is [understanding the errors](FORECAST_ERRORS.md). Historical references to website v0.6 below describe the retired comparison.

## 2 January 2027 · v0.8 offline candidate

- [v0.8 study and reproduction steps](v0_8/README.md). Trained on 355 SkyPixel evenings, then scored 644 matched later evenings at seven other sites and the 50 Burnaby reports. The snapshot candidate ordered 78.7% of unequal Burnaby pairs correctly but flagged 9 grey evenings at 36. Two-window v0.6 still did better on peak warmth across seven sites. Keep the live forecast unchanged.
- Eight directions were comparable on 426 evenings. True solar direction beat the opposite but did not consistently lead. Morning data are needed for a sunrise swap. Keep the private visitor summary and all generated files under ignored `local-data/saanjh-0.8/`.

## 2 January 2027 · Burnaby daily reports

- [Replayed 50 consecutive evenings](burnaby/README.md) with both website models and the offline candidates. Verified both website functions against Python on all 50. Local images, scores, agreement tables and gallery stay under `local-data/burnaby/`.
- The website v0.6 comparison ordered 77.7% of unequal pairs correctly against the camera colour index, versus 68.8% for v0.5. Both gave low scores on two of the three colourful evenings. The old v0.1 control reached 78.4% while missing all three at a 36-point cutoff. Ranking alone is insufficient for advice. No change to production scoring.

## 2 January 2027 · Camera transfer and Indian collection

- The [new checks](v0_7/TRANSFER.md) compare 644 matched western camera evenings with two outcomes. Neither change v0.7 nor two-window v0.6 showed a conclusive lead over the other. The Brown probe found that mean colour missed warm patches in 59 of 233 warm crops.
- The seven additional airport sites have a fixed 300-evening schedule. Check the ignored eastern grid cache and report before resuming the overnight command. No eastern performance result is claimed at this checkpoint.
- Added a [local one-day collector](sky_study/README.md#collect-the-two-browser-scores) to the existing pilot. The Patiala adapter smoke test was outside the decision window and never entered the panel. Keep the live models fixed.

## December 2026 · Website comparison

The public comparison uses the adjusted v0.6 single-window forecast. v0.5 still supplies the main forecast and advice. The original Phase 1–3 notes below describe earlier work.

1. Completed the Stanford activity models, Brown image judge, camera pilot and [satellite replay work](sky_study/README.md). The outcomes measure different things.
2. Compared the two v0.6 variants using omitted cities and later dates. Tested two [v0.7 camera targets](v0_7/README.md) using SkyPixel, then evaluated frozen forecasts at additional airports.
3. Tested the adjusted index against the original percentile and a uniform reduction. The [full results](v0_7/HIGH_SCORES.md) show the cost of retaining an 80-point alert threshold. Added an on-demand private website benchmark. No visitor submissions trained these fits.
4. Exported the six single-window tree ensembles for browser inference. The parity check covers 1,791 historical fields, 500 synthetic scenes and two boundary cases.

Next, collect consecutive paired Indian forecasts and ratings. Preserve issue times, isolate unseen locations and dates, and report disagreement between observers. Review separately consented photos for measurement quality. Test satellite data only if it can arrive before the forecast cutoff. Keep all proposed alert changes behind a new evaluation.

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
- 21:38 IST · Image judge upgrade. Keep original five camera folds and top-crop CatBoost baseline. Primary outcome is human pairwise agreement on 440 twilight images. CLIP embeddings use a fixed encoder, camera-centered ridge regression and a training-only twilight weighting.
- 21:39 IST · Implemented image-only CLIP ranking, paired camera bootstrap and camera pilot integration. The initial candidate uses fixed alpha 3 and training weights 1 + 6 times squared twilight score.
- 21:46 IST · Encoder downloaded and checksum verified. Running full Brown feature extraction and checking time per batch. Four image tests pass.
- 21:49 IST · LAION V1 ViT-B/32 weights downloaded. NIMA MobileNet ONNX output kernel and bias match the original idealo aesthetic checkpoint exactly. Running frozen baselines on the same images.
- 21:52 IST · Added reusable local JPEG scoring and LAION/NIMA median scores to the blind camera comparison. Reference models never enter the judge training features.
- 21:54 IST · Both frozen reference passes finished. All 8,534 normalized image vectors and NIMA predictions are local. Running five-fold comparisons and rescoring the camera pilot.
- 21:55 IST · Held-out Brown twilight pair agreement was 72.95% for the new judge, 58.54% for CatBoost, 53.02% for LAION and 57.00% for NIMA. Paired 95% interval for the gain over CatBoost was +6.79 to +23.22 points. Testing robustness.
- 21:56 IST · The new judge beat the previous judge in all five folds. On the 36 cameras with at least ten pairs, agreement was 71.6% versus 60.2%. Rescored all 57 pilot evenings. Added cache and weighting checks. No volunteer outcomes yet.
- 21:57 IST · Reproduced the results after formatting. Twelve research tests, all five review packs, 64 app tests, 480 parity cases, scenarios and standalone checks passed. Next step is independent human review. The live forecast is unchanged.
- 22:02 IST · Contest evaluation started with fixed weights and the existing 39 likely sunset titles from DPChallenge 959. Also test all 165 AVA entries and flag the published NIMA split. No training.
- 22:03 IST · Retrieved a 66 MB AVA byte range. The NIMA test split has 16 of 165 matched IDs and five of the 39 likely sunsets. Added a second source, the 2021 Wikimedia Cities at dusk and dawn results, for a cross-check.
- 22:04 IST · Verified checksums of all 165 AVA entries and matched both colour features for each of the 39 earlier likely sunsets. Comparing frozen models on all unequal pairs and larger rating gaps, with no fitting on contest data.
- 22:05 IST · All 39 likely sunsets had 6,193 votes. Pair agreement for vision 65.59%, LAION 63.56%, NIMA 81.24%, original 56.28%. The new judge shared zero of five top picks with voters. Checking NIMA training IDs and completing the Commons test.
- 22:06 IST · Confirmed exact published NIMA training overlap by image ID and full vote histogram for 149 of 165 photos, including 34 of 39 sunset candidates. Created a local sortable comparison of model and human selections.
- 22:07 IST · Finished 268 contest photos. Wikimedia star-point agreement among 103 usable thumbnails was 62.0% for vision, 58.3% for the earlier judge, 54.3% for LAION and 50.2% for NIMA. One panorama was too small. Verified local-data/contest-review.html with 39 linked entries. No model changes.
- 22:14 IST · Range study started. Brown has 69 twilight ratings at or below 0.2 and 63 at or above 0.8 out of 440. Evaluate both ends and overall ranking across held-out cameras, keep the existing within-camera comparison, exclude contest images from training.
- 22:16 IST · Compared global CLIP ridge, camera-centered ridge and nonlinear variants on the Brown development folds. Global training gave better cross-camera separation but lost within one viewpoint. Keep the camera ranker and add a separate score for standalone photos using a training-only reference distribution.
- 22:17 IST · Implemented the standalone range judge. It combines two parts whole-scene regression and one part camera-relative regression. Each test fold gets a percentile reference using only inner held-out predictions from other cameras. Started training.
- 22:18 IST · First standalone run. Spearman rose from 0.475 to 0.601. Average human scores increased from 0.243 to 0.758 across five bands. The competition set exposed saturation when comparing polished photos with webcam predictions, so the scale needs further work before release.
- 22:19 IST · Replaced the saturating percentile scale with a bounded logistic fit to the actual Brown ratings. Added an explicit extrapolation flag and tests for camera leakage, batch independence and monotonicity.
- 22:20 IST · The new 0–100 curve lowered mean absolute error from 18.97 to 17.36 compared with fitting the same scale to the old judge. On 39 likely competition sunsets agreement rose from 65.6% to 68.4%, still zero shared top-five choices. Added paired camera resampling.
- 22:21 IST · Camera bootstrap gives a 0.42–2.83 point reduction in absolute error. Fixed 20 and 80 cutoffs identified only 3 of 69 very poor and 2 of 63 exceptional examples. Test separate binary curves for the two ends, retaining a continuous expected rating.
- 22:23 IST · Separate tail estimates identified 14 of 69 very poor scenes and 27 of 63 exceptional ones, with 28 and 62 flags respectively. Human means by band 23, 33, 48, 62 and 75. Checking how often these flags transfer to competition photos.
- 22:24 IST · Standalone judge documented in CAMERA_RESULTS.md. Offline training complete, 14 research tests and 64 app tests, scenarios, 480 parity cases, standalone and lint checks passed. Competition transfer remains limited. No forecast changes.
- 2026-12-16 21:14 IST · Started Saanjh 0.6 as a standalone weather experiment. Use only GFS low, middle and high cloud fractions for 16 locations. Fit on Stanford labels from scratch. Primary tests are later dates and unseen cities with the Phase 1 ranking and top-15% metrics. No live changes.
- 2026-12-16 21:16 IST · Built the matched 1,791-row archive with raw GFS layers and a reduced-input 0.5 comparison. The first candidate uses only 16 three-layer points. Equal weight on predicted training-city residual percentile and high-activity flag, three seeds, fixed throughout evaluation.
- 2026-12-16 21:17 IST · Started four expanding date folds and ten leave-one-city-out folds. Joining previous predictions only after the new forecasts are made. Reusing the same city weighting, selection budget and seven-day bootstrap as Phase 1.
- 2026-12-16 21:17 IST · First candidate later-date AUC 0.761 and top-15% precision 41.7%. Held-city AUC 0.773 and precision 43.0%. The advantage over the previous learned methods is uncertain. Adding a combined unseen-city and later-date test without changing model parameters.
- 2026-12-16 21:19 IST · Combined transfer test withheld the last 60 observed dates and each target city. AUC 0.779 and selection precision 34.5%. A fixed 0.50 threshold flagged 76 evenings, 27 met the target and 63 positives were missed. This is an exploratory rule.
- 2026-12-16 21:19 IST · Camera agreement was 58.4% and 56.7%, below the earlier ranker on both sites. Test an optional two-window GFS variant using the same model and splits. Use both forecast blocks from one initialization, with cloud change and interpolation. No short on-site window substitution.
- 2026-12-16 21:22 IST · Two forecast windows improved AUC to .772 on later dates, .788 for held cities and .808 on both together. Transfer precision rose to 40.2%, while later-date precision fell to 40.4%. Fitting a separate two-window bundle and checking whether archived India runs can supply equivalent inputs.
- 2026-12-16 21:24 IST · Added the India replay adapter using forecast hours 6 through 18 from a single archived midnight GFS cycle, with validated grid cells and timestamps. Rechecking the paired camera pilot with both variants.
- 2026-12-16 21:26 IST · Completed 57 camera checks. The two-window model agreed with the camera judge on 57.9% and 57.5% of pairs. India replay checks passed, but scores were close for the three examples. Preparing usage instructions and verification.
- 2026-12-16 21:27 IST · Verified cached India replays and both original weather studies. Generated the offline score cutoff comparison for the two 0.6 variants and reduced 0.5. All 64 app tests and 480 browser parity scenarios passed.
- 2026-12-16 21:28 IST · All 909 dashboard settings matched saved predictions. Reloaded both model bundles. Independent rank calculation reproduced AUC on all three protocols. Updated Phase 1 archive access to expose a raw field without changing existing score inputs.
- 2026-12-16 21:29 IST · Re-ran 7 new model tests, 7 Phase 1 tests, both study verifiers, both cached scoring paths and report checks. Documented candidate and limits under research/v0_6. The public site and forecast model remain unchanged.

## GOES-18 camera study

- Reproduction instructions and results are in [sky_study](sky_study/README.md). Work is isolated on the research branch. Keep raw images, station records, generated reports, satellite scans, private reviews and model outputs under ignored local-data.
- Matched 72 SkyPixel site-evenings and 27 separate Project Sunset reports. The physical rule failed against local cloud cover. Adding the open fraction helped, but the reversed-direction control was as good or better. Neither rule qualifies for release.
- Prepared five offline review packs and a proposed 90-day Indian panel. No volunteers have been enrolled. Do not substitute webcam votes for real outings. Only bring in approved IMD observations for diagnostics and use a validated Indian data source for any local challenger. Keep the public heuristic unchanged.
