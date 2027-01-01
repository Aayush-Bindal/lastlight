# Working on Saanjh

## Session continuity

Read [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) before starting substantial work. It records the project's purpose, user priorities, current release, research completed, limitations, and the recommended next steps. Treat it as a navigation aid and verify current code, Git state, and linked research before making decisions.

## Current release and research boundaries

- Production is [Saanjh](https://saanjh.aayushbindal.me/) from `main`. The standard model is india-0.5. The website also offers an opt-in, adjusted v0.6 single-window comparison. Keep the primary score, advice, confidence, saved inputs and feedback version tied to v0.5. The optional JSON export adds a separate experimental field.
- Use all 16 GFS cloud samples at sunset or show unavailability. Never infer two six-hour windows from the short twilight frames. The two-window variant, v0.7 camera models, satellite rules and image judges remain research only.
- The only browser model artifact is `lastlight/experimental-data.mjs`. It contains numeric tree parameters and an empirical interpolation curve. Do not edit it by hand. See [export instructions](research/v0_6/README.md#browser-comparison). Check browser parity with the trusted local research bundle before changing the model. No private visitor or camera data belongs in browser assets.
- Read [progress](research/PROGRESS.md), [decisions](research/DECISIONS.md) and [high-score checks](research/v0_7/HIGH_SCORES.md) before new experiments. Keep the previously reviewed Patiala dates diagnostic only. The next benchmark needs unseen Indian evenings, ordinary conditions, several locations and fixed lead times. Check both misses and false alarms.
- Evaluate shared feedback only with the [private workflow](research/v0_7/HIGH_SCORES.md#private-website-feedback). Match consent, observation revision and forecast. Never reuse a previous photo after an edit or borrow another visitor's forecast. Keep private reports, CLI output and photos out of Git.
- The hosted [rating form](api/README.md#evaluate-shared-observations) uses consent on submission. Keep the notice next to the button. Send photo consent only for an explicitly attached photo on that submission or its retry. Selecting stars, attaching a file, skipping and reopening an evening send nothing.

## Project layout

- Keep the root build and verification commands stable. The build helpers live in `tools/`, and the Python integration tests live in `sunset_model/tests/`.
- Keep deployment entry points in `api/`. The site and API must work without `research/`, `archive/` or `local-data/`.
- Put offline studies under `research/`. See [research instructions](research/README.md) for benchmark modules and the separate Phase 1 checks. Run these from the repository root.
- Keep historical material in `archive/`. The local release extracts under `archive/releases/` are ignored. Never edit those copies as part of the active application.

## Website and model

- Edit the PWA in `lastlight/`. Run `node build_standalone.mjs` after web changes and commit the refreshed `Lastlight-Forecast.html` with the source.
- Keep weather scoring and solar geometry aligned across `lastlight/model.mjs`, `sunset_model/twilight.py`, and `sunset_model/sky.py`. Update the weather adapters and existing checks when inputs or replay rules change.
- Keep live, replay, and sample modes usable. Preserve forecast provenance, visible warnings, local caching, and JSON exports when changing those flows. Describe the index as a heuristic until observational evaluation supports stronger claims.
- Preserve PWA installability and offline samples. Update the precache list in `lastlight/sw.js` when paths change and advance its cache version when cached files change. Keep `lastlight/` as the Vercel output directory.
- Keep real observation data, observer codes, SQLite databases, exports, and `.vercel/` metadata out of commits. The checked-in `sunset_model/ratings.csv` is a header-only template.

Run relevant checks from the repository root using Python 3.10+ and Node.js 22+.

```sh
python -B -m unittest discover -s sunset_model
python -B sunset_model/check_scenarios.py
node check_history.mjs
node build_standalone.mjs --check
```
