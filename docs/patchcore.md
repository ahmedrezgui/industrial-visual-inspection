# PatchCore on a CPU

[Recorded run](results/patchcore-r18-v1.json) · [Configuration](../configs/patchcore.toml) · [Reference detector](baseline.md)

## Reproduce

Follow the [data guide](dataset.md) for bottle and grid, run the audit and [baseline evaluation](baseline.md), then use a fresh output directory for each command. Keep the original manifest for both methods. The optional CPU environment needs the official [torchvision ResNet-18 ImageNet weights](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html). Review the applicable weights and dataset terms before use. The loader checks the full SHA-256 before deserialization.

```sh
uv sync --locked --extra patchcore
curl -fL https://download.pytorch.org/models/resnet18-f37072fd.pth -o artifacts/resnet18-f37072fd.pth
uv run --locked --extra patchcore inspect-patchcore fit --output artifacts/patch-v1
uv run --locked --extra patchcore inspect-patchcore evaluate --models artifacts/patch-v1 --output reports/generated/patch-v1
uv run --locked --extra patchcore inspect-patchcore predict --model artifacts/patch-v1/bottle.npz --image data/mvtec_ad/bottle/test/broken_small/014.png --output reports/generated/example
uv run --locked --extra patchcore inspect-compare reports/generated/spatial-v1/metrics.json reports/generated/patch-v1/metrics.json
```

Set `PATCHCORE_WEIGHTS` or pass `--weights` to use a different location. The comparison checks the manifest, split configuration, scoring policy and individual test identities before counting changed decisions. Run it on complete local reports. Published summaries omit individual samples.

## Method

This implementation adapts [Roth et al., Towards Total Recall in Industrial Anomaly Detection](https://arxiv.org/abs/2106.08265) to a laptop. It uses a smaller frozen backbone, capped sampling, exact NumPy search and a shared top-tail score in place of the paper's reweighting. Published paper numbers are not directly comparable.

1. Resize the full frame to 256 × 256, normalize RGB with ImageNet statistics and extract layer2 and layer3 features. Pool local neighborhoods, align the coarse grid, normalize descriptors and concatenate into a 32 × 32 grid of 384-dimensional vectors.
2. Sample 128 patches per normal training frame. Project them to 64 dimensions for greedy farthest-first selection with seed 42. Retain 2,048 original vectors per category. The 3 MiB float32 bank limits search cost. Rare normal patterns can still be missed, and contaminated training patches could hide real defects.
3. Take the Euclidean distance to the closest normal vector anywhere in the bank. This tolerates movement but loses absolute position. Upsample and smooth with a four-pixel Gaussian. Score the mean of the largest 0.5% of values.
4. As in the baseline, calibrate strict exceedance on the normal holdout at the 95th image and 99.9th pixel percentiles. Freeze both before scoring the original test partition. No defect labels enter fitting or threshold selection.

## What changed

Run `309c20a` used PyTorch 2.10.0+cpu and torchvision 0.25.0+cpu with two compute threads on the same Windows 11 i7-11370H as the baseline. The full checkpoint adds 46.8 MB on disk, shared between categories. A second fit produced byte-identical archives for both categories. Both methods used identical image identities, annotations, resolution, aggregation and calibration policy. Distances and RGB deviations have different units.

| Category | TP / FN | FP / TN | Precision | Recall | F1 | Pixel AP | Pixel IoU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bottle | 63 / 0 | 0 / 20 | 1.0000 | 1.0000 | 1.0000 | 0.7029 | 0.4446 |
| Grid | 41 / 16 | 4 / 17 | 0.9111 | 0.7193 | 0.8039 | 0.2771 | 0.2061 |

- **Bottle** recovered all 12 baseline misses. All 63 defect masks overlapped the annotations. Pixel recall reached 97.4% but precision was only 45.0%. Broad activations make this useful for directing a reviewer, risky for measuring defect area. Just 20 normal test bottles give limited evidence about false alarms.
- **Grid** recovered 41 misses but lost both of the baseline's positive detections. Neither old alarm overlapped the corresponding defect. Of 41 new positive decisions, 40 intersect the annotation. The exception is metal contamination 006. All 12 breaks triggered an alarm. Misses included 6/11 glue, 5/12 bent, 3/11 metal contamination and 2/11 thread images.
- Inspect `grid/fp_good_002.png` locally. A corner response took the score to 0.5667 against 0.5558. In `grid/fn_glue_001.png`, the subtle annotated region near the top went unmarked and the score was 0.4906. A true image alarm alone cannot establish spatial accuracy.
- Normal validation triggered two alarms per category. The four false alarms on 21 good test grids show why a holdout quantile cannot guarantee a field defect rate. Before deployment, test unseen lots, lighting and shifts in alignment, collect more normal validation examples and set costs for misses versus unnecessary reviews. Keep this test set out of that process.

Prefer PatchCore for assisted inspection on these two categories. Retain the spatial model as a fast, interpretable reference. Neither model has been validated for autonomous rejection or a new camera.
