# 50 evenings in Burnaby

Local research replay of [Steven Smethurst’s Project Sunset reports](https://github.com/funvill/project-sunshine/tree/60e4de2b40ab0f2df40d758831db9c0b38c7162b/reports), 12 November through 31 December 2026. No live feeds, training or website changes. Keep all photos, observations, model files and individual predictions in the ignored `local-data/` folder. The local gallery embeds the crops. Do not publish it.

## What the cameras measure

The pinned report has one 100 × 100 JPEG per evening. Its score measures warm sky across the best five frames in a window from 35 minutes before sunset through 25 minutes after. The warm percentage describes the peak frame. See [the source method](https://github.com/funvill/project-sunshine/blob/60e4de2b40ab0f2df40d758831db9c0b38c7162b/nas/sunset-daily.py) and [thumbnail builder](https://github.com/funvill/project-sunshine/blob/60e4de2b40ab0f2df40d758831db9c0b38c7162b/tools/build_reports.py). A single crop near sunset can miss a burst of colour elsewhere or later. Neither outcome is a human beauty rating.

The report marks 36 evenings grey, 11 with some colour and 3 colourful. Report all 50, and also the 41 with only cm4-window-4. The earlier setup changed several times, including on one colourful day. The previous 28-date Burnaby study overlaps this one. Treat this as a diagnostic at one winter location.

## Results

The two website functions matched the replay code on every date. Six GFS runs and one ICON run used 06 UTC instead of 12 UTC. All 50 had 16 GFS profile points. Satellite motion was unavailable on one date. The earlier NCAR comparison has 28 dates. No missing values are scored as zero.

| Forecast or check | Agreement, all dates | Agreement, stable camera | Colour vs grey, all dates |
| --- | ---: | ---: | ---: |
| Website v0.5 | 68.8% | 69.0% | 81.0% |
| Website v0.6 | 77.7% | 74.9% | 94.4% |
| Single-window v0.6 using six-hour means | 73.9% | 71.1% | 93.5% |
| Two-window v0.6 | 74.2% | 72.0% | 94.0% |
| Original v0.7 | 73.8% | 73.1% | 96.4% |
| Change v0.7 | 76.6% | 73.7% | 94.6% |

There are 962 unequal pairs, 558 with a stable camera. The legacy v0.1 control reached 78.4% overall and 78.0% on the stable camera. Even that control placed all three colourful evenings below 36. At the website's v0.5 boundary of 36, v0.5 placed 3 of 36 grey evenings above the boundary and 6 of 14 non-grey evenings below it. Applying the same boundary to the experimental website score as a diagnostic produces 0 and 12 respectively. The latter ranked the strongest evening third despite giving it just 27.1 points. This is a scale problem as well as a ranking problem.

On the crops, LAION reached 73.8% agreement, Brown's photo scale 62.9% and NIMA 32.4%. These methods see one frame after the event. Never use these values as evidence of forecast skill or as a replacement for human labels. Keep the live models fixed until an independent test with Indian locations and direct ratings.

## What goes into each forecast

The calendar and Burnaby city proxy (49.25, −122.97) are fixed independently of the report. The private camera coordinates are unknown. The decision time is 50 minutes before calculated sunset. The join checks the reported local time (UTC−07 for these dates), a maximum five-minute difference and at least 45 minutes of lead. Actual forecast delivery times are unknown.

- **Weather.** Modified [Open-Meteo single runs](https://open-meteo.com/en/docs/single-runs-api) data (CC BY 4.0), ECMWF IFS, NOAA GFS and DWD ICON. Use 12 UTC or an earlier cycle from that date if the run or required fields are missing. Record each provider's actual run in the CSV. No observed weather from the report and no historical aerosol input. Require three providers and 16 points per provider at each of −15, 0 and +10 minutes.
- **Website.** v0.5 combines those providers. Provider columns are its individual contributions. The optional v0.6 comparison uses all 16 GFS points at sunset. Check both scores independently with the website JavaScript. These are replays, not records of what a visitor saw.
- **Other weather models.** The original Stanford fits, v0.6 research models and v0.7 variants use cloud averages reconstructed from 13 hourly GFS values across 18–00 and 00–06 UTC. Both blocks use the same forecast cycle. Earlier cycles keep the same valid times. The two-window model retains the relative position of sunset within those blocks. Also repeat the original [NCAR GFS](https://doi.org/10.5065/D65D8PWK) comparison only on its 28-date calendar with native six-hour means. Do not mix those columns with the hourly reconstruction.
- **Satellite.** NOAA GOES-18 cloud masks and heights, three scans, with a five-minute buffer on creation times. The opposite-direction scores are controls. Missing motion estimates stay blank. See [satellite study](../sky_study/README.md).
- **Photos.** The [Brown judges and references](../phase-2-images/README.md) see only the JPEGs. The photo scale runs from 0 to 100. CLIP, CatBoost, Ridge, the lower-crop control, LAION, NIMA and the Phase 1 ranker retain native units. Warm and saturation are fractions. The forecast indices are comparisons rather than calibrated probabilities.

## Reproduce from the project root

Use Python 3.11+ with the existing trusted [weather](../v0_7/README.md) and [photo](../phase-2-images/README.md) bundles, including both reference models, the Phase 1 GFS bundle, the previous NCAR grids and Node 22+. Only the satellite step needs the separate environment with h5py. Never load untrusted joblib files.

1. Create `local-data/burnaby/` and save the [pinned repository ZIP](https://codeload.github.com/funvill/project-sunshine/zip/60e4de2b40ab0f2df40d758831db9c0b38c7162b) there as `report.zip`. The extractor checks the report digest, paths, dates, camera, file sizes and image dimensions.
2. Run the following commands. The weather collector resumes from its cache. Omit the weather collection command and remove the satellite fetch flag for an offline repeat after collection.

```sh
python -B -m unittest research.burnaby.test_replay
python -B -m research.burnaby.runs --fetch
python -B -m research.burnaby.goes --fetch
python -B -m research.burnaby.weather_scores
python -B -m research.burnaby.parity
python -B -m research.burnaby.photos
python -B -m research.burnaby.report FORECAST_SHA256
```

3. Replace `FORECAST_SHA256` with the digest printed by `weather_scores`. Only the final command joins predictions to the report and checks the JPEG hashes. Open `local-data/burnaby/gallery.html` locally. The sortable table includes the early-cycle flag, image and provider comparisons. See `scores.csv` for full precision and `agreement.csv` for day counts, pair counts, ordering agreement and Spearman correlations.

Agreement counts correctly ordered pairs of evenings with different reference scores. Tied predictions get half credit. The grey comparison uses only pairs with one grey and one non-grey evening. Pairs share dates and cannot be treated as independent trials. Avoid choosing models or thresholds from these results alone.
