# Phase 1 · Can weather identify the evenings people post about?

The strongest practical result came from including clouds between the viewer and the setting sun. On archived GFS forecasts, the same CatBoost classifier improved from 0.699 to 0.741 AUC on later dates. Among the top 15% of evenings, precision rose from 33.3% to 40.6%. Read the [experiment record](../EXPERIMENTS.md) and [decision](../DECISIONS.md) before interpreting those results.

## Reproduce the study

Run from the repository root with Node 22+ and Python 3.14.4. The following PowerShell commands use a separate environment. Skip the environment creation step if it already exists.

```powershell
uv venv --python 3.14.4 local-data/weather-env
$python = ".\local-data\weather-env\Scripts\python.exe"
uv pip install --python $python -r research/phase-1-weather/requirements.txt
& $python -B research/phase-1-weather/test_study.py
& $python -B -m research.benchmarks.stanford_data --fetch
& $python -B research/phase-1-weather/archive.py
& $python -B research/phase-1-weather/train.py gfs
& $python -B research/phase-1-weather/train.py era
& $python -B research/phase-1-weather/verify.py
node research/phase-1-weather/check_report.mjs
```

After dependency setup, only the Stanford fetch and archive commands need network access. They reuse cached files. The first checks the pinned Stanford CSV hash and fills 150 ERA5 batches. The second requests 360 small NetCDF subsets sequentially and updates `local-data/weather-study/status.txt`. Respect data provider limits. Resume an interrupted download by repeating its command. For a damaged grid identified during validation, move that specific file aside and run the archive command again.

Open `local-data/weather-study/report.html` offline. Switch sources and evaluation protocols to see calibration, per-city results, errors, feature importance and uncertainty. Regenerate the HTML alone with `report.py`. Each source folder holds out-of-sample predictions in `future.csv` and `cities.csv`, results in `metrics.json` and final models fitted to all rows in `models.joblib`. Only load locally trained bundles you trust. The final models never generate the reported held-out scores. The verifier reloads them for a smoke test and recomputes evaluation metrics separately from the prediction files.

## What the targets mean

[Emma Pierson's study](https://cs.stanford.edu/~emmap1/sunset_paper.pdf) and its [supplement](https://cs.stanford.edu/~emmap1/sunsets/supplementary_information.zip) supply a binary flag and a continuous residual after adjusting sunset posting activity for time. The flag marks the top 15% in each city over the study period. A quiet evening can still have a beautiful sky. The weather models never see photographs, raw post counts, site scores, city identity or dates as predictors. The ranker uses city to form training groups. The flag and residual are labels only. Their original normalization used the study period, so even the temporal split is a retrospective test against a fixed historical target.

## Weather inputs

- **Archived forecasts** use modified NCEP GFS 0.25° data from [NSF NCAR GDEX](https://doi.org/10.5065/D65D8PWK). For each local date, use the 12 UTC initialization and the six-hour mean cloud cover containing sunset, ending at lead 12 or 18 hours. A minimum eight-hour gap between initialization and 45 minutes before sunset guards against using a later cycle. Historical publication timestamps were not independently established. These forecasts were initialized many hours before sunset. They cannot test a fresh 45-minute update.
- **Reconstructed conditions** use modified ECMWF/Copernicus ERA5 via [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Interpolate cloud layers and local two-metre humidity at sunset. Use the hourly precipitation accumulation covering sunset. This includes observations from after the forecast decision. Keep these runs separate.
- Both reuse only geometry and weather access utilities from the existing project. Each downtown point has total, low, middle and high cloud cover. Sample along sunset azimuth and two tracks displaced 25 km on either side. Average each layer separately over 25–75 km and 150–350 km. Add the azimuth, variability of total cloud cover, minimum across tracks of maximum low cloud, and local high cloud minus average low cloud along the tracks. Several samples can share a grid cell.
- Layer cover is a fraction of sky. It does not directly measure cloud height, thickness or optical depth. This run excludes those measurements, aerosol loading, visibility, winds and terrain obstructions. The GFS subset also omits rain and humidity. The two weather sources differ in timing and available inputs.

The study has no site imports, endpoint, deployment step or user-submitted observations. All downloaded material, models, individual predictions and generated reports stay under ignored `local-data/`.
