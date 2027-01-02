# Saanjh research

The website uses only v0.5. The [former v0.6 comparison](v0_6/README.md#browser-comparison) runs offline. The other research models run offline. New sessions should first read the repository's [project handoff](../PROJECT_CONTEXT.md), then the [latest results and plans](PROGRESS.md), [research decisions](DECISIONS.md), [high-score study](v0_7/HIGH_SCORES.md) and [private ratings check](v0_7/HIGH_SCORES.md#private-website-feedback).

Experiments run offline after data collection. Each study has its own inputs and evaluation rules. Neither the PWA nor the rating API imports research code. Keep data and generated reports under the ignored `local-data/` directory.

| Start here | What it covers |
| --- | --- |
| [Forecast errors](FORECAST_ERRORS.md) | Research priorities before another fit, including human ratings, cloud timing and haze |
| [v0.8 sun-relative forecast](v0_8/README.md) | Test cloud geometry, eight directions, held-out cameras and private saved forecasts |
| [50 evenings in Burnaby](burnaby/README.md) | Replay the website and research models, then compare the forecasts with Project Sunset crops and daily colour scores |
| [Camera transfer and next tests](v0_7/TRANSFER.md) | Compare forecasts against two colour measures, check averaging on Brown and prepare Indian field trials |
| [Saanjh 0.7 and 0.6 calibration](v0_7/README.md) | Predict recorded sky colour and separate a relative activity score from a probability |
| [Satellite and camera study](sky_study/README.md) | Compare camera colour, replay satellite scans and evaluate outing advice separately |
| [Saanjh 0.6 weather candidate](v0_6/README.md) | Train new weather models, replay an Indian evening and compare cutoff decisions |
| [Phase 1 weather models](phase-1-weather/README.md) | Train and verify models using Stanford city-days and historical weather |
| [Phase 2 image judge](phase-2-images/README.md) | Learn preferences from Brown photographs and test on unseen cameras |
| [Phase 3 paired cameras](phase-3-cameras/README.md) | Compare frozen forecasts with independent sky sequences and conduct a blind review |
| [Weather results](EXPERIMENTS.md) | Later dates, unseen cities, cloud comparisons and limitations |
| [Image and camera results](CAMERA_RESULTS.md) | Brown beauty rankings and the paired Yosemite and Sequoia pilot |
| [Research decisions](DECISIONS.md) | The next image, camera and Indian validation studies |
| [External benchmarks](benchmarks/README.md) | Stanford data preparation, the earlier rule comparison and Brown camera labels |
| [Progress log](PROGRESS.md) | Checkpoints from weather, image and camera studies |

Run benchmark modules from the repository root with `python -B -m research.benchmarks.<module>`. The Python CLI still owns the photo reference reader used by `review-photos`.

## Inspect clouds and rated photographs

Run these optional research commands from the repository root. Install Pillow in your Python environment for reading pixels. The regular forecast and HTML review use the standard library.

```sh
python -m pip install Pillow
python -B -m research.benchmarks.satellite new-delhi 2025-07-15 local-data/delhi-2025-07-15
```

The satellite tool saves the [NASA GIBS](https://gibs.earthdata.nasa.gov/layer-metadata/v1.0/) Aqua MODIS daytime image, two cloud maps, the original colour scales and a report in a new folder. The six sample locations follow the forecast bearing. Cloud-top height is in metres. Optical thickness describes attenuation of light and is dimensionless. Physical depth in metres also requires cloud-base information. Each interval describes a map colour bin. A missing retrieval can mean clear sky, absent coverage or a failed retrieval. The daily mosaic lacks the precise observation and publication times needed to use it for a live forecast. Keep it for investigating past errors. [Height scale](https://gibs.earthdata.nasa.gov/colormaps/v1.3/MODIS_VIIRS_Cloud_Top_Height.xml) · [Optical thickness scale](https://gibs.earthdata.nasa.gov/colormaps/v1.3/MODIS_VIIRS_Cloud_Optical_Thickness.xml)

For a geostationary experiment over India, request INSAT-3DS cloud top properties (`3SIMG_L2B_CTP`) and daytime cloud microphysics (`3SIMG_L2C_CMP`) through an approved MOSDAC account. Check the HDF fields, quality flags, coverage, acquisition and arrival times before pairing a frame to a decision. The archive and product credentials belong on a collector outside the public PWA. [Product catalogue](https://mosdac.gov.in/docs/INSAT-3DS_Operational_Products_V1.pdf) · [Download API](https://www.mosdac.gov.in/downloadapi-manual)

### Build and review a reference pool

Use the [AVA archive](https://huggingface.co/datasets/TPagent/AVA), [AVA vote file](https://github.com/ylogx/aesthetics/tree/master/data/ava) and the public titles from [DPChallenge 959](https://www.dpchallenge.com/challenge_results.php?CHALLENGE_ID=959). The titles file is a local JSON object keyed by image ID with a title string as each value. The first command accepts the full AVA vote file or its challenge 959 rows. If the reference CSV already exists, start with the second command.

```sh
python -B sunset_model/photo_references.py local-data/ava959.txt local-data/ava959_titles.json local-data/AVA_dataset.zip local-data/sunset-references.csv
python -B sunset_model/sunset.py --db :memory: review-photos local-data/sunset-references.csv local-data/references.html
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 review-photos local-data/sunset-references.csv local-data/observations.html --lead 180
```

The reference pool uses titles to select likely evening scenes from a mixed sunrise and sunset challenge. It retains all qualifying ratings with at least 50 votes. Photos stay with their photographers. The CSV stores IDs, links, vote counts, weighted mean ratings and two colour measurements. These approximate the browser's warm-pixel fraction and saturation. The report tests the average rating of five similar photos against the overall average, leaving out the target each time. Whole-photo ratings can reflect composition, editing and foreground subjects. Competition entries may underrepresent grey skies.

After [importing consented observations](../api/README.md#manual-observation-imports), the third command pairs the original live forecast and local majority rating with three visual references selected by colour. Multiple photos for a site and day contribute their median measurements. Keep reports private because they include coordinates and dates. Use a fresh output filename each time.

The existing training command learns score corrections from pre-sunset weather and local human verdicts, including evenings without photos. The photo pool helps review misses after sunset. Its scores never become Indian outing labels. Keep the candidate experimental until it improves results on later dates and held-out cities.
