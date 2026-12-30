# Spatial RGB baseline

**The detector flagged 51 of 63 defective bottles and 2 of 57 defective grids.** It raised no image alarms on the 41 normal test frames. Both grid alarms missed the annotated regions entirely. This baseline is useful for studying alignment and threshold failures, and unsuitable for automated acceptance decisions.

[Recorded aggregate results](results/spatial-rgb-v1.json) · [Dataset and split policy](dataset.md) · [Model implementation](../src/industrial_inspection/baseline.py) · [Configuration](../configs/baseline.toml)

## Reproduce the run

Use Python 3.12 and the locked dependencies. Follow the [MVTec AD setup](dataset.md) and set `MVTEC_ROOT` if the images live outside `data/mvtec_ad`. Run from the repository root. The example uses ignored directories. Choose unsynced directories outside the checkout for models and reports on cloud-synced machines.

```sh
uv sync --locked
uv run --locked inspect-data
uv run --locked inspect-baseline fit --output artifacts/spatial-v1
uv run --locked inspect-baseline evaluate --models artifacts/spatial-v1 --output reports/generated/spatial-v1
```

Each baseline command requires a **new output directory** to preserve prior experiments. Fit and evaluation take the same optional `--root` and `--manifest` arguments. Both reconstruct split assignments and check the content hashes of the frames they read. Evaluation also checks that each artifact matches its category and the exact manifest bytes. Regenerating the manifest after a data change requires a new fit.

Fit writes one compressed NPZ per category containing two numeric arrays and versioned JSON metadata. Evaluation writes `metrics.json` and a five-panel PNG per test image. Each panel shows the model input, ground truth, anomaly map, thresholded mask and overlay. The color scale spans zero to twice the category's pixel threshold, with higher scores clipped for display. Raw scores determine the metrics. The overlay shows only flagged pixels.

### Single-image inference

Select the model for the known product category and supply a grayscale or RGB PNG. For example, after the fit, run the following with a local image named `bottle.png`.

```sh
uv run --locked inspect-baseline predict --model artifacts/spatial-v1/bottle.npz --image bottle.png --output reports/generated/prediction
```

The output contains `result.json`, a floating-point heatmap in `scores.npz`, a binary `mask.png` and a four-panel `comparison.png`. No ground truth is assumed. Keep models and visualizations local. The [dataset license](dataset.md#access-and-license) applies to the source images.

## Why this reference model?

Bottle rims occupy roughly consistent locations. Grid openings move with texture orientation and position. A separate reference per category tests whether spatial correspondence alone is enough to detect unusual appearance. Fitting uses only normal images and needs no pretrained weights or GPU.

1. Resize RGB to 256 × 256 with bilinear interpolation and scale intensities to [0, 1]. Repeat grayscale values across channels.
2. On the training partition, update the per-location, per-channel mean and population variance with Welford's algorithm. Only running statistics are needed. Floor the standard deviation at 0.04 to limit amplification in nearly constant regions.
3. Compute the absolute distance from the mean divided by the floored standard deviation for each channel. Average the three channels and apply a 9 × 9 box filter with reflected borders. This produces a continuous spatial anomaly map.
4. Average the largest 328 values (the top 0.5%, rounded up) for the image score. This reduces sensitivity to isolated noisy pixels. The score has no probability interpretation.

### Calibration on normal validation images

For each category, take the 95th percentile of validation image scores and the 99.9th percentile of all validation pixel scores. Both use the higher observed order statistic and a strict greater-than decision. The image alarm and pixel mask are independent. A few flagged pixels can appear on an image below the alarm threshold.

| Category | Train | Validation | Image threshold | Pixel threshold | Validation alarms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bottle | 167 | 42 | 2.913648 | 2.642605 | 2/42 |
| Grid | 211 | 53 | 2.134918 | 1.982538 | 2/53 |

These alarm counts describe the calibration sample. They are not an independent estimate of future false alarms. The bottle false positives concentrated along the outer rim. On grid, ordinary mesh openings triggered repeated responses. The small validation sets limit the precision of tail estimates.

## Official test results

The model settings and thresholds were fixed before evaluation. The test partition supplied no training or calibration examples. The positive class is defective. AUROC measures ranking across thresholds. Average precision (AP) weights precision by increments in recall. Precision is the fraction of alarms that are correct, recall is the fraction of positives detected, and F1 is their harmonic mean. The [metric implementation](../src/industrial_inspection/metrics.py) uses the continuous scores for ranking and the saved thresholds for decisions.

| Category | AUROC | AP | Precision | Recall | F1 | TP | FP | TN | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bottle | 0.9762 | 0.9925 | 1.0000 | 0.8095 | 0.8947 | 51 | 0 | 20 | 12 |
| Grid | 0.7009 | 0.8712 | 1.0000 | 0.0351 | 0.0678 | 2 | 0 | 21 | 55 |

The grid test set contains 57 defective frames out of 78 (73.1%). That high prevalence puts its AP in context. Only two images exceeded the threshold. Perfect precision across two alarms provides little evidence of reliable inspection.

### Localization

Pixel metrics pool all 256 × 256 test maps within each category, including normal images with all-false ground truth. Masks use nearest-neighbor resizing. All annotated test masks retained at least one positive pixel. IoU is intersection divided by union over the pooled masks. These results should only be compared at the same resolution and with the same pooling policy.

| Category | Pixel AUROC | Pixel AP | Precision | Recall | F1 | IoU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bottle | 0.90312 | 0.51550 | 0.88580 | 0.21610 | 0.34743 | 0.21024 |
| Grid | 0.63888 | 0.01086 | 0.00260 | 0.00028 | 0.00051 | 0.00026 |

Only 0.69% of grid pixels were defective. The grid masks covered 10 of 35,339 positive pixels and produced 3,834 false positives. Bottle masks covered 67,937 of 314,384 positive pixels. Strong image ranking on bottles still left most annotated pixels unmarked.

### What went wrong?

| Category | Image alarms on defective examples |
| --- | --- |
| Bottle | Large break 20/20, small break 19/22, contamination 12/21 |
| Grid | Bent 0/12, broken 0/12, glue 1/11, metal contamination 1/11, thread 0/11 |

Inspect these files in the local evaluation directory.

- **Partial localization** — `bottle/tp_broken_small_014.png` highlights the damaged left rim. Its mask overlaps 412 of 1,179 annotated pixels.
- **Missed defect** — `bottle/fn_contamination_004.png` shows a subtle dark region along the lower rim. Its score of 2.1070 stayed below 2.9136 and no pixels crossed the mask threshold.
- **Correct image label, wrong location** — `bottle/tp_contamination_003.png` flags the lower outer edge while the annotation is on the right. All 817 flagged pixels lie outside the defect.
- **Texture response** — `grid/tp_glue_001.png` highlights repeating mesh openings away from the glue. The other grid alarm also had zero overlap. In `grid/fn_broken_010.png`, the score was just below threshold and all 597 flagged pixels missed the breaks.

Ordinary changes in alignment or brightness can produce residuals in high-contrast areas. The examples suggest that location-specific matching is brittle on textures. They do not isolate lighting as a cause. Zero false alarms on 20 and 21 normal test images cannot establish a factory false-alarm rate.

## Run conditions

Code revision `0ed0ad3`, seed 42, Windows 11, Intel Core i7-11370H CPU, Python 3.12.8, NumPy 2.6.0, Pillow 13.0.0, SciPy 1.18.1 and scikit-learn 1.10.0. A repeated fit in this environment produced byte-identical model files. The [aggregate JSON](results/spatial-rgb-v1.json) preserves the full settings, manifest digest, model digests and confusion counts. Per-image records and licensed imagery remain local.

| Category | Artifact bytes | Median score time | P95 score time |
| --- | ---: | ---: | ---: |
| Bottle | 597,321 | 1.95 ms | 2.84 ms |
| Grid | 407,565 | 1.84 ms | 2.45 ms |

Timings cover one call to `Reference.score` per preprocessed test image during this run. They exclude loading, decoding, resizing, thresholding, rendering and network overhead. They are descriptive timings from a single CPU run. End-to-end latency, throughput and memory remain unmeasured.
