# Can satellite imagery improve the advice to go outside?

A research-only experiment. The website and the rating endpoint do not load this directory. Run commands at the repository root. All outputs, intermediate predictions, source data and reviewer files stay under ignored `local-data/`. Only publish code, synthetic tests and aggregate findings. Confirm permission before training on third-party material, sharing files or publishing any derived model.

## Phase 1 · Measure the outcome

Use Python 3.12. These commands assume PowerShell.

```powershell
uv venv --python 3.12 local-data/sat-env
$py = "local-data/sat-env/Scripts/python.exe"
uv pip install --python $py -r research/sky_study/requirements.txt
& $py -B -m unittest discover -s research/sky_study -t .
& $py -B -m research.sky_study.cameras
```

Place the [SkyPixel snapshot](https://github.com/funvill/skypixel/tree/c1f3781bd145b1c8178303a9aeb6d12defdd869b/images) by Steven Smethurst under `local-data/skypixel-audit/skypixel/images/`. Only the five subfolders named in `cameras.CAMS` and their original `output.json` files are needed. No weather backfills or chart pixels. Use the [Brown study](../phase-2-images/README.md) with references for the optional `local-data/image-study/held-out.csv` comparison.

Each camera contributes one mean colour per timestamp. Assume Pacific wall time, with approximate sunset at the supplied town reference point. Verify clocks, source delays, crop changes and actual horizons before formal evaluation. Require 11 of 13 samples at five-minute intervals within two minutes, the centre sample and five distinct colours. Run this test for the sunset hour and a baseline hour centred 90 minutes earlier. The change is the difference between the means of the three largest (R − B)/(40 + R + B) values in those hours. A blue sky fading to grey can score highly. Each town uses the median across **all** its cameras. Missing views exclude the evening. Peak time is the minute of maximum warmth on the sampled grid, with later times breaking ties.

`camera-targets.json` contains 182 White Rock evenings and 184 Whistler evenings. `camera-summary.json` compares matched camera pairs on dates with both a seven-day shift and a 90-minute earlier control. The table reports Spearman correlation. Brightness and saturation use sunset-hour means.

| Pair in CAMS order | Days | Fixed red excess | Change | 7 days apart | Earlier | Brightness | Saturation |
|---|---:|---:|---:|---:|---:|---:|---:|
| White Rock 1–2 | 150 | .177 | .463 | .215 | −.039 | .653 | .313 |
| White Rock 1–3 | 125 | .318 | .725 | .208 | .230 | .455 | .432 |
| White Rock 2–3 | 127 | .107 | .530 | .076 | .128 | .533 | .377 |
| Whistler 1–2 | 131 | .340 | .497 | −.062 | .338 | −.359 | .553 |

The change signal beats fixed warmth across the four pairs. Brightness or saturation sometimes shows stronger agreement. Camera agreement can reflect shared light loss and exposure. These are development dates, with no independent human outing verdicts.

**Separate human comparison.** Across 1,632 unequal beauty pairs within cameras from 440 Brown twilight images, upper-crop warmth agreed with people 58.3% of the time, saturation 60.4%, NIMA 59.1%, LAION 57.5% and the frozen CLIP judge 70.4%. Each pair counts equally here, while [the earlier 73.0% result](../CAMERA_RESULTS.md) weights cameras equally. Brown mixes sunrise and sunset and rates the full scene. A single frame cannot validate a temporal change.

## Evaluation protocol before satellite replay

Use all 61 local dates in October and November 2025 in both towns. Freeze satellite estimates before opening camera targets. Use a common decision 45 minutes before the earlier sunset, and at least five minutes between file creation and that decision. Creation time alone cannot prove historical availability. Compare a local cloud baseline, static sunward geometry, motion and an opposite-direction control. Report coverage and within-town rank correlation on identical dates. October is development, November a later diagnostic. Both months have already appeared in the camera study. Never promote a model using this proxy alone.

For an eventual release, compare against actual saved live predictions, on fresh Indian dates and unseen regions, at similar recommendation rates. Measure false trips, misses, skipped observations and stability across cities. Keep the public score unchanged while evidence is incomplete.
