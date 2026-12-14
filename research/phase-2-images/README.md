# Phase 2 · Can images alone predict a preference?

The judge ranks two images from one viewpoint. It uses pixels only. Its output has no probability interpretation and no common 0–100 scale across cameras. See [results](../CAMERA_RESULTS.md) for the held-camera test.

## Data and credit

Pierre-Yves Laffont, Zhile Ren, Xiaofeng Tao, Chao Qian and James Hays, [Transient Attributes for High-Level Understanding and Editing of Outdoor Scenes](http://transattr.cs.brown.edu/), SIGGRAPH 2014. The authors link [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We use their unaligned images, downsample and crop them, and derive statistics. Images, annotations, weights and individual scores stay local.

Use the original `annotations.tar` and `unaligned_images.tar` from the authors. Do not substitute the small preview set from the earlier benchmark. The annotations have aggregate beauty scores and counts of confident votes. A count of five confident votes qualifies an attribute. Counts alone cannot measure inter-rater agreement. The joint sunrise/sunset attribute cannot separate morning and evening.

## Reproduce

Run from the repository root. Use the Python 3.14.4 environment from [Phase 1](../phase-1-weather/README.md), including its PowerShell `$python` variable. The source downloads use the authors' published HTTP endpoints. Verify hashes before use. The image archive is about 1.85 GB. The scripts read members in memory.

```powershell
uv pip install --python $python -r research/phase-2-images/requirements.txt
& $python -B -c "from research.benchmarks.brown_study import annotations; annotations(fetch=True)"
curl.exe --fail --show-error -C - -o local-data/brown/unaligned_images.tar http://transattr.cs.brown.edu/files/unaligned_images.tar
& $python -B research/phase-2-images/test_judge.py
& $python -B research/phase-2-images/images.py
& $python -B research/phase-2-images/judge.py
```

Inspect `local-data/image-study/` for coverage, features, held-out scores, metrics and the final fitted bundle. Load only trusted, locally generated models.

## Evaluation

1. Join on the complete camera and frame identifier. Drop repeated fingerprints of quantized 16 × 12 thumbnails. This catches duplicates but can miss near-duplicates. Assign whole camera IDs to five folds by SHA-256. Sequences from one camera stay together.
2. Extract colour, brightness, texture and contrast in a fixed upper crop. A matched lower crop is a control. The crop is a proxy for sky coverage. Foreground objects, lens effects, camera orientation and exposure remain potential confounders.
3. Train the primary CatBoost ranker on all eligible training scenes, with QueryRMSE grouped by camera. Compare against the same model trained on the lower crop, a ridge regression on within-camera deviations, and raw warmth and saturation. No frame names, attribute votes, dates, place IDs or weather values enter pixel features.
4. Evaluate using only predictions from withheld cameras. Report all scenes, the subset with sunrise/sunset attribute above 0.8, and pairs from that subset with a beauty gap above 0.15. The last test describes easier distinctions. Attribute scores select evaluation subsets only.
5. Compare every unequal beauty pair within a camera. Count tied predictions as half, then average camera results equally. The intervals resample cameras jointly 2,000 times with fixed predictions. Reused frames make raw pair counts a poor measure of sample size.

Fit one final judge to the Brown data for the [camera pilot](../phase-3-cameras/README.md). Freeze the weather estimates separately. Volunteer votes are the independent test of whether the image ranking transfers.
