# Does a brighter clear horizon improve the forecast?

**Keep the public v0.5 score.** The offline 45-point variant found more of Stanford’s positive evenings but produced 19 more high scores on negative evenings in the final period. At the same number of outings its precision improved by only 0.74 percentage points. The earlier v0.4 rule ranked these US evenings better than either v0.5 rule. That result merits a comparison on future Indian forecasts.

## Reproduce the study

Run from the repository root with Python 3.12 and uv. On Windows, tzdata supplies the US time zones. Only the commands with `--fetch` download research data. All downloaded material, dated scores and generated reports stay in ignored `local-data/` directories. The web app, weights, ratings store and scheduled report do not depend on this code.

```sh
uv run --no-project --python 3.12 --with tzdata python -B -m research.benchmarks.stanford_data --fetch
uv run --no-project --python 3.12 --with tzdata python -B -m research.benchmarks.stanford_benchmark
python -B -m research.benchmarks.brown_study --fetch
uv run --no-project --python 3.12 --with-requirements requirements.txt python -B -m research.benchmarks.brown_study --pixels
python -B -m research.benchmarks.external_report
```

Open `local-data/research-report.html` to switch periods and expand city-level rankings. For row-level inspection use `local-data/stanford/scores.csv`. The Stanford and Brown folders each contain an aggregate `results.json`. Re-running the scoring steps needs only the cache and installed dependencies. To use Brown labels alone, place the original `annotations.tar` in `local-data/brown/` and run `python -B -m research.benchmarks.brown_study`.

## Stanford city-day benchmark

Source: Emma Pierson, [Detecting and Predicting Beautiful Sunsets](https://cs.stanford.edu/~emmap1/sunset_paper.pdf), [supplementary data](https://cs.stanford.edu/~emmap1/sunsets/supplementary_information.zip). The supplied Good Sunset flag identifies the top 15% of normalized posting activity per city. It is an indirect measure of public interest. City size, who posts, local scenery and unusual events can all affect it. We used only city and date to retrieve weather and the supplied flag to evaluate rankings. No Instagram images or personal profiles were collected.

All 1,791 unique city-days matched weather, with 270 positives across 10 cities and 180 distinct dates from November 2015 to May 2016. We fixed the final 36 dates (April 26 onward) as a later comparison. The earlier 1,431 rows contain 227 positives. The final 360 contain 43. No parameters were fitted. The paper already reported a connection with low cloud cover, so this test is exploratory. Future experiments must treat this split as seen.

We used modified [ERA5 data via Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) from ECMWF / Copernicus, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This is reanalysis of conditions around sunset. It cannot measure the quality of a forecast issued three hours earlier. We selected one downtown coordinate per city, estimated solar geometry for the local date, then looked up UTC hours including rollovers into the next day. The 16 points along three paths and three times reuse Saanjh’s geometry, weather interpolation and broad cloud-layer scoring. The underlying 0.25° grid can put adjacent points in the same cell. Local horizon obstructions, vertical profiles and observed aerosol loading are absent. The Saanjh rules all use the same fixed haze assumption. The US reanalysis uses a single provider, while the Indian live workflow can use three forecasts.

The downloader coalesces grid cells in windows of up to 14 days, using 150 batches and 2,948 location windows on the pinned CSV. It validates coordinates, time axes and units before caching. It paces requests, stops on HTTP 429 and reuses completed files. Follow the [Open-Meteo usage limits](https://open-meteo.com/en/pricing) for noncommercial research.

### Results on the final 36 dates

| Rule | Mean city AUC | Precision at 15% | Recall at 15% | Positive below 36 | Negative at least 65 |
|---|---:|---:|---:|---:|---:|
| v0.5 | 0.718 | 21.1% | 37.7% | 9 | 25 |
| v0.4 | 0.804 | 21.1% | 38.0% | 5 | 14 |
| v0.5 with 45-point horizon | 0.745 | 21.9% | 38.7% | 2 | 44 |
| Lower total cloud cover | 0.643 | 22.6% | 27.3% | — | — |

The experiment scales only the direct contribution after cloud glow by 1.5, then recomputes the phase blend. Its 30-point control must reproduce the original v0.5 index for every evening. The cloud-only baseline ranks by 100 minus overhead total cloud cover at sunset. Threshold counts describe the index, not the precise outing text. A negative Stanford label can still be a pleasant sunset.

Within each city, AUC counts how often a positive outranks a negative, with ties worth half. Precision and recall use the highest-ranked 15% per city, with fractional credit for ties and fractional outing budgets. City averages give each eligible city equal weight. Los Angeles and San Diego have zero positives in the final period, so AUC and recall cover eight cities. Precision and raw threshold counts include all ten.

For the 45-point change versus v0.5, the middle 95% of 1,000 paired resamples spanned +0.0175 to +0.0445 AUC and 0 to +5.4 percentage points of precision. Each draw resampled whole seven-day blocks jointly across cities, including one short final block. There were only six blocks, and cities with undefined AUC drop out of a draw. Treat these ranges as sensitivity checks.

## Brown camera study

Source: Laffont, Ren, Tao, Qian and Hays, [Transient Attributes for High-Level Understanding and Editing of Outdoor Scenes](http://transattr.cs.brown.edu/), SIGGRAPH 2014. Derived same-camera measurements under the project’s [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) licence. The original project serves data over HTTP. HTTPS had a certificate hostname mismatch. The script checks the annotation archive against a locally observed SHA-256, not an independently signed publisher checksum. It reads two fixed members without unpacking the archive. HTTP previews have no independently verified checksum.

Of 8,571 images from 101 cameras, 441 met a combined sunrise/sunset score above 0.8 and at least five confident votes each on that attribute and beauty. Requiring at least five votes on glowing, colorful and clouds left 429 images from 74 cameras. For 1,562 same-camera pairs with different beauty ratings across 61 cameras, the image with the higher attribute also had the higher beauty rating this often, counting attribute ties at half and weighting cameras equally.

| Human-rated attribute | Agreement |
|---|---:|
| Glowing | 68.9% |
| Colorful | 61.0% |
| Clouds | 51.7% |

These are associations between human judgments about the whole scene. The joint sunrise/sunset label and incomplete timing and location metadata prevent pairing this set to actual sunset forecasts. Pairs from the same camera also reuse images.

We verified partial access to both original image archives. A smaller proof of access requested two deterministic preview IDs per eligible camera without selecting on beauty. Only 10 of 122 preview URLs returned images. Five cameras had two images and four had distinct beauty labels. This is too small to judge the browser’s warm-pixel fraction or saturation. Do not train on these four pairs. If pursuing image scoring, hold out complete cameras, measure the sky independently of foreground objects, and validate on consented Indian examples.

## Decision before any release

Freeze a follow-up rule and compare it with v0.4 and v0.5 on the same future Indian live forecasts at fixed leads. Check both ranking and worthwhile outings at equal budgets across later dates and held-out cities, including ordinary sunsets. Measure the change in false alarms at the displayed thresholds. Do not promote a change based solely on reanalysis, camera attributes or selected historical misses.
