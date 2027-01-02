# Research decisions

## Current decision · January 2027

Show only v0.5 on the website. Keep the earlier comparison available to offline studies. Pause new fits and [investigate forecast errors](FORECAST_ERRORS.md) against direct observations.

## Previous decision · December 2026

Offer the adjusted single-window score alongside v0.5 as an optional comparison. It can use the existing GFS snapshot. The site cannot reproduce two adjacent six-hour cloud averages from its three twilight samples. Keep the two-window and camera models offline. The [held-out tests](v0_7/HIGH_SCORES.md) show that reducing high scores can also hide worthwhile evenings. Keep the current outing advice until prospective Indian ratings support a replacement. Earlier phase decisions below are historical.

## Phase 1 · Weather models

Keep the public forecast unchanged. Carry forward the archived GFS CatBoost classifier for selecting a short list of evenings and the ranker for ordering evenings. Keep the local-only CatBoost comparison. The model with the strongest ranking did not have the best precision. [Experiment results](EXPERIMENTS.md) give the trade-offs.

No production accuracy claim follows from these experiments. Stanford's social signal can reward events unrelated to sky quality. Historical US data cannot establish performance in Patiala. The previous rule benchmark used other splits and weather assumptions. Comparing headline values between studies would be misleading.

## Parallel pilots and future validation

2. **Independent image judge.** Match Brown beauty annotations to the source images and check reuse terms, sky coverage, duplicates and rater agreement. Test on unseen cameras, with entire sequences held together. Keep the forecast, date and location hidden from the judge. If the available labels measure general scene appeal, evaluate them as such. A small blinded volunteer sample can check whether the ranking transfers to actual sunsets.
3. **Paired camera study.** Confirm archive permissions, coordinates, timestamps and seasonal sunset visibility at each site. Collect consecutive evenings including ordinary skies. Freeze forecasts at predetermined lead times and retain the issued inputs. Score independent image sequences only after sunset. Compare the sunward tracks to equally spaced control tracks and test extra weather variables one family at a time. Reserve entire sites and later periods for testing.
4. **Indian validation.** Compare the frozen candidate and the live baseline on identical evenings with direct, consented human ratings. Predefine an outing budget and measure precision, recall, calibration and false alarms by lead time. Require repeatable gains across locations with acceptable uncertainty before considering a live change.

The [image judge](phase-2-images/README.md) and [paired camera pilot](phase-3-cameras/README.md) now run locally. The swipe game remains deferred. Model predictions must stay separate from the labels used to judge them.
