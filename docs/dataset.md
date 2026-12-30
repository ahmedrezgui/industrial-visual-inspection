# MVTec AD dataset

This project uses the original [MVTec Anomaly Detection Dataset](https://www.mvtec.com/company/research/datasets/mvtec-ad) by MVTec Software GmbH. The initial subset pairs an object (**bottle**) with a repeating texture (**grid**). These categories exercise different image structures while keeping the download small.

## Access and license

Read MVTec's terms before downloading. The images and annotations are covered by [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). MVTec prohibits commercial use of the dataset. Sharing licensed material requires attribution, a license link and an indication of changes. Shared adaptations must follow the ShareAlike terms. Contact MVTec if the intended use is unclear.

Use the [official downloads](https://www.mvtec.com/company/research/datasets/mvtec-ad/downloads). MVTec lists bottle at 148 MB and grid at 153 MB, compared with about 4.9 GB for the full benchmark. Reserve at least 1 GB for the two archives, extraction and local reports. Use a tool with tar and XZ support. No dataset is included in the repository.

## Directory layout

Extract the two category archives into the same directory. Keep the original filenames and use the directory **above** the categories as the dataset root. Store it outside the checkout or under the ignored `data/` directory. Keep raw images, masks and generated previews out of version control.

```text
mvtec_ad/
  bottle/
    train/good/<id>.png
    test/good/<id>.png
    test/<defect>/<id>.png
    ground_truth/<defect>/<id>_mask.png
  grid/
    ...
```

Only defect-free examples belong in training. A defective test image pairs with its pixel mask by category, defect name and filename stem. The same numeric stem can occur in several folders. Never join images and masks by position in two sorted lists.

Keep the official test set sealed for final evaluation. File checks and counts can cover both splits. Make preprocessing decisions and estimate thresholds using training data and a separate holdout drawn from it.

## Reproduce the audit

Use Python 3.12 and [the locked environment](development.md). Run commands from the repository root. The default root is `data/mvtec_ad`. Set `MVTEC_ROOT` for an external directory. In PowerShell, for example, use the following if you have put the archives in a local application data directory.

```powershell
$base = Join-Path $env:LOCALAPPDATA 'industrial-visual-inspection'
$env:MVTEC_ROOT = Join-Path $base 'mvtec_ad'
New-Item -ItemType Directory -Force -Path $env:MVTEC_ROOT
tar -xf "$base/bottle.tar.xz" -C $env:MVTEC_ROOT
tar -xf "$base/grid.tar.xz" -C $env:MVTEC_ROOT
```

Extract once into an empty directory. The table gives the SHA-256 digests measured on the two downloaded files for comparison with this run. These are local observations, not signatures from MVTec.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| bottle.tar.xz | 155,880,244 | `726512129cb3b1f47d4f6cd7c7fc9170db7fc209132249c788fec06029cb5dc3` |
| grid.tar.xz | 160,763,852 | `d94a9a651cbfaee22c94d06cf8fa8204a590c872362de0489eb34f1645328de8` |

```sh
uv sync --locked
uv run --locked inspect-data --config configs/mvtec.toml --output reports/generated/manifest.json
```

An explicit `--root` overrides the environment. Edit a copy of [the TOML config](../configs/mvtec.toml) to select other categories. Each category needs at least two normal training images, both kinds of test image and matching ground truth.

The command verifies and decodes each PNG, checks for consistent dimensions within a category, requires binary nonempty defect masks and rejects missing or unmatched annotations. It compares SHA-256 digests of decoded RGB bytes across splits to catch exact duplicates even when file encoding differs. The manifest includes relative paths, per-image splits, defect types, dimensions by category and hashes of decoded images and masks. A failed validation exits with a nonzero status. Compare counts to the table below to detect incomplete copies. The audit cannot identify every missing image or near-duplicate.

## Split policy and observed inventory

The [indexer](../src/industrial_inspection/mvtec.py) orders normal training filenames by the SHA-256 digest of `seed/category/filename` within each category. The first 20% by rank are held out for validation with seed 42. The count rounds to the nearest integer, keeping at least one image in each partition. Moving the dataset or adding a category leaves existing assignments unchanged. Changing the seed, filenames or file inventory can change them.

| Category | Source pixels | Train | Validation | Test normal | Test defective | Masks |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Bottle | 900 × 900 RGB | 167 | 42 | 20 | 63 | 63 |
| Grid | 1024 × 1024 grayscale | 211 | 53 | 21 | 57 | 57 |
| Total | | 378 | 95 | 41 | 120 | 120 |

Bottle defects comprise broken large (20), broken small (22) and contamination (21). Grid defects comprise bent (12), broken (12), glue (11), metal contamination (11) and thread (11). The audit found no exact cross-split image duplicates. The holdout can estimate false alarms on normal products. It cannot measure defect recall.

## Image and mask contract

[`load_sample`](../src/industrial_inspection/imaging.py) returns native-resolution RGB `uint8` arrays in height × width × channel order and boolean height × width masks. Grayscale intensity is repeated across channels. Normal images receive all-false masks in memory. Defective images require matching source masks with values 0 and 255.

`prepare_sample(sample, size=256)` is an example of a deterministic square resize. It uses bilinear interpolation for the image, nearest neighbor for the mask and scales RGB to `float32` in [0, 1]. The size is an explicit argument. Downsampling can erase small defects, and square resizing would distort non-square inputs. Preserve the original files for localization evaluation.

## Training-only exploration

Run the [notebook](../notebooks/mvtec_eda.ipynb) after the audit. The optional `notebook` group provides the kernel and execution tools. The output path below is relative to the notebook directory. The audit creates the destination directory when using the default output.

```sh
uv run --locked --group notebook jupyter execute notebooks/mvtec_eda.ipynb --output=../reports/generated/mvtec_eda_run --timeout=180
```

Open the resulting `reports/generated/mvtec_eda_run.ipynb` in a notebook viewer. Use a local, unsynced output directory if the checkout is cloud-synced. Keep the source notebook free of outputs. The [analysis utilities](../src/industrial_inspection/eda.py) reject validation and test samples before decoding any pixels.

These results use native-resolution training images, Pillow 13.0.0 grayscale conversion and NumPy 2.6.0. Pixel statistics pool all intensities on a 0–255 scale. Percentiles summarize the distribution of individual frame means. SD is the population standard deviation.

| Category | Pixel mean | Pixel SD | Frame mean P05 | P50 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bottle | 136.32 | 92.90 | 134.20 | 136.08 | 138.61 |
| Grid | 114.77 | 42.05 | 99.34 | 116.08 | 129.84 |

The bottle previews show a dark circular opening against a bright background. This helps explain the large within-frame contrast alongside a narrow range of frame means. The grid previews show different mesh orientations, and their frame means span a wider range. A fixed pixel reference could flag normal shifts in orientation or brightness. That risk needs to be measured on held-out normal images before choosing a threshold.

## Reference

Paul Bergmann, Michael Fauser, David Sattlegger and Carsten Steger. [MVTec AD — A Comprehensive Real-World Dataset for Unsupervised Anomaly Detection](https://www.mvtec.com/fileadmin/Redaktion/mvtec.com/05_research_teaching/datasets/mvtec_ad.pdf), CVPR 2019.
