# Working on Saanjh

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
