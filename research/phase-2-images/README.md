# Phase 2 · Can images alone predict a preference?

The judge ranks images from one viewpoint using pixels only. Its score is relative to other frames from that camera. See [results](../CAMERA_RESULTS.md) for the held-camera test.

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
curl.exe -fsSL -o local-data/image-study/clip-b32.onnx https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/onnx/vision_model.onnx
curl.exe -fsSL -o local-data/image-study/laion.pth https://raw.githubusercontent.com/LAION-AI/aesthetic-predictor/main/sa_0_4_vit_b_32_linear.pth
curl.exe -fsSL -o local-data/image-study/nima.onnx https://huggingface.co/cromsc/nima-mobilenet-aesthetic/resolve/9884a024f1f186109a52a111a99733f5b281e6d8/nima_mobilenet_aesthetic.onnx
& $python -B research/phase-2-images/vision.py
& $python -B research/phase-2-images/references.py
& $python -B research/phase-2-images/judge.py --references
```

Inspect `local-data/image-study/` for coverage, features, held-out scores, metrics and the final fitted bundle. Load only trusted, locally generated models.

Use `judge.py --score photo.jpg --references` to score one or more local JPEGs with the fitted judge, LAION and NIMA. Omit `--references` for the fitted judge alone. A higher relative score indicates a preference among images from the same viewpoint. The score has no fixed 0–100 scale.

During training, `--vision` adds the CLIP judge to the original baselines and skips the external comparisons. Running the training command with no arguments reproduces the earlier crop models and replaces the local bundle. Each downloaded model file is checked against a pinned SHA-256 before inference.

## Vision judge and reference models

The [CLIP ViT-B/32 encoder](https://huggingface.co/Xenova/clip-vit-base-patch32) produces 512 normalized features. We trim 5% at each edge to reduce clock overlays and resize to 224 × 224. The whole central frame includes scenery. For each training fold, subtract the weighted mean of each camera's vectors and beauty labels. Fit ridge regression with penalty 3, weighting each training image by 1 + 6 times its squared sunrise/sunset attribute score. Missing attributes receive unit weight. This emphasizes twilight while keeping ordinary scenes. At prediction time the model receives only image features.

Two frozen references use the same trimmed frame. [LAION Aesthetics V1](https://github.com/LAION-AI/aesthetic-predictor) applies its ViT-B/32 linear weights to the normalized CLIP vector. [NIMA](https://research.google/blog/introducing-nima-neural-image-assessment/) predicts a distribution over 1–10. We use its mean, scaling RGB to −1 through 1 for MobileNet. The [ONNX conversion](https://huggingface.co/cromsc/nima-mobilenet-aesthetic) has matching output weights and bias to the [idealo aesthetic model](https://github.com/idealo/image-quality-assessment). We compare each model's ordering against the same human preferences. Neither reference supplies training labels. Pretraining image overlap with the historical camera archive is unknown.

## Evaluation

1. Join on the complete camera and frame identifier. Drop repeated fingerprints of quantized 16 × 12 thumbnails. This catches duplicates but can miss near-duplicates. Assign whole camera IDs to five folds by SHA-256. Sequences from one camera stay together.
2. Extract colour, brightness, texture and contrast in a fixed upper crop. A matched lower crop is a control. The crop is a proxy for sky coverage. Foreground objects, lens effects, camera orientation and exposure remain potential confounders.
3. Refit the original CatBoost ranker with QueryRMSE grouped by camera. Keep the lower crop, linear regression, warmth and saturation baselines for comparison.
4. Evaluate using only predictions from withheld cameras. Report all scenes, the subset with sunrise/sunset attribute above 0.8, and pairs from that subset with a beauty gap above 0.15. The last test describes easier distinctions.
5. Compare every unequal beauty pair within a camera. Count tied predictions as half, then average camera results equally. The intervals resample cameras jointly 2,000 times with fixed predictions. Reused frames make raw pair counts a poor measure of sample size.

Fit one final judge to the Brown data for the [camera pilot](../phase-3-cameras/README.md). Freeze the weather estimates separately. Volunteer votes are the independent test of whether the image ranking transfers.
