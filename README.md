# Axial · Industrial Visual Inspection

[![Quality checks](https://github.com/ahmedrezgui/industrial-visual-inspection/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmedrezgui/industrial-visual-inspection/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)](pyproject.toml)
[![React and TypeScript](https://img.shields.io/badge/React-TypeScript-146E91)](dashboard/package.json)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2463EB)](compose.yaml)

**Find unusual parts and show a reviewer where to look.** Axial learns from defect-free images, scores a new product and highlights suspicious regions. Quality teams can inspect individual images, review past decisions and track alarm rates without retaining uploaded photos.

On **161 MVTec AD test images**, a CPU PatchCore variant caught **63/63 defective bottles** and **41/57 defective grids**. It raised four false alarms on good grids. The spatial RGB baseline caught only two grid defects. [Compare methods and failure cases](docs/patchcore.md).

[Run the demo](#try-it-locally) · [Watch the walkthrough](docs/walkthrough.gif) · [Read the API guide](docs/api.md) · [Deploy with Docker](docs/deployment.md)

![Axial flagging a gouge near the upper-right bolt hole of a synthetic flange](docs/workspace.png)

*Live FastAPI inference on an original synthetic flange, using the spatial RGB detector. The yellow region covers the gouge. Small isolated responses elsewhere illustrate how pixel alarms can include noise. The benchmark below uses separate, licensed images.*

## Try it locally

For Docker with Linux containers, run `docker compose up --build --wait` and open [Axial on port 8080](http://127.0.0.1:8080). The [deployment guide](docs/deployment.md) explains how to extract sample inputs and load custom models.

For native development, use Python 3.12, [uv](https://docs.astral.sh/uv/) 0.14.0 and Node.js 22.18.0 with npm. From a fresh checkout, generate the synthetic demo once.

```sh
uv sync --locked
uv run --locked python scripts/demo.py
```

Point the API at the generated model. Use `export INSPECTION_MODELS_DIR=artifacts/demo/models` in a POSIX shell or `$env:INSPECTION_MODELS_DIR="artifacts/demo/models"` in PowerShell. Start the API in the same terminal.

```sh
uv run --locked uvicorn industrial_inspection.api:create_app --factory --host 127.0.0.1 --port 8000
```

Start the dashboard in a second terminal at the repository root.

```sh
cd dashboard
npm ci --engine-strict
npm run dev -- --host 127.0.0.1
```

Open [Axial](http://127.0.0.1:5173). Browse to `artifacts/demo/images/synthetic_flange/test/gouge/gouge.png` and click **Run inspection**. Switch between the overlay, heatmap, mask and original. Repeat with `good/clean.png`, then open **History** or **Analytics**. The demo needs no GPU, pretrained weights or external dataset.

### API example

```sh
curl http://127.0.0.1:8000/api/v1/models
curl -f -H "Content-Type: image/png" --data-binary @artifacts/demo/images/synthetic_flange/test/gouge/gouge.png "http://127.0.0.1:8000/api/v1/predict?model=synthetic_flange%2Fspatial-rgb-v1" -o artifacts/result.json
```

The [HTTP contract](docs/api.md) covers upload limits, PNG layers, thresholds, history filters and CSV export. The service keeps decision metadata in SQLite. Configure a separate database for demo traffic. The **Models** page displays measured benchmark results independently of the local history.

## Architecture

```mermaid
flowchart LR
  data[MVTec AD or synthetic fixtures] --> audit[Audit and split manifest]
  audit -->|Normal training images| fit[RGB reference or PatchCore bank]
  audit -->|Normal validation images| cal[Calibrate thresholds]
  fit --> cal
  cal --> artifact[Versioned category artifact]
  artifact --> engine[Shared Python scorer]
  audit -->|Held-out test data| eval[Offline evaluation]
  engine --> eval
  eval --> reports[Metrics and local review panels]
  ui[React + TypeScript + Tailwind] <-->|Image and JSON| api[FastAPI]
  api <-->|In-memory inference| engine
  api <--> db[(SQLite metadata)]
```

The [Python package](src/industrial_inspection/) separates data preparation, scoring, evaluation and service routes. [TOML configurations](configs/) specify resolution, seeds and calibration policy. The [dashboard](dashboard/src/) uses Vite in development and Nginx in [containers](deploy/). [Tests](tests/) use synthetic inputs. The [EDA notebook](notebooks/mvtec_eda.ipynb) explores the normal training partition.

## Reproduce the benchmark

Follow the [MVTec AD access and license guide](docs/dataset.md) for bottle and grid. Set `MVTEC_ROOT` or use `data/mvtec_ad`. Keep the official test partition for evaluation.

```sh
uv run --locked inspect-data
uv run --locked inspect-baseline fit --output artifacts/spatial-v1
uv run --locked inspect-baseline evaluate --models artifacts/spatial-v1 --output reports/generated/spatial-v1
uv run --locked inspect-baseline predict --model artifacts/spatial-v1/bottle.npz --image data/mvtec_ad/bottle/test/broken_small/014.png --output reports/generated/bottle
```

For offline batches pass multiple PNG paths after `--image`. Follow the [PatchCore commands](docs/patchcore.md#reproduce) to install the optional CPU stack, verify the ResNet-18 checkpoint, fit memory banks and run the paired comparison.

## MVTec AD test results

| Category / method | Image AUROC | Image AP | Recall | Pixel AUROC | Pixel AP |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bottle / RGB | 0.9762 | 0.9925 | 0.8095 | 0.9031 | 0.5155 |
| Bottle / PatchCore | 1.0000 | 1.0000 | 1.0000 | 0.9824 | 0.7029 |
| Grid / RGB | 0.7009 | 0.8712 | 0.0351 | 0.6389 | 0.0109 |
| Grid / PatchCore | 0.8296 | 0.9417 | 0.7193 | 0.9658 | 0.2771 |

The [spatial reference](docs/baseline.md) and [PatchCore variant](docs/patchcore.md) use the same normal training split, normal calibration holdout and 161 test images. Pixel metrics use 256 × 256 maps. Review the recorded [baseline](docs/results/spatial-rgb-v1.json) and [PatchCore](docs/results/patchcore-r18-v1.json) reports.

Image AUROC measures ranking across thresholds. Average precision (AP) emphasizes retrieval of positive examples. Recall uses the frozen operating threshold. Bottle pixel precision reached only 45% with PatchCore despite perfect image decisions on this small subset. The local evaluation panels show input, annotation, heatmap, mask and overlay side by side.

### CPU performance

On an Intel Core i7-11370H, PatchCore median scoring time was **78.76 ms** for bottles and **78.71 ms** for grids, about 12 images/s sequentially. RGB took about 1.9 ms. These measurements exclude file handling, HTTP and rendering. See [p95, memory, throughput and layout optimization](docs/performance.md) for conditions and numerical differences.

## Verification

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
npm --prefix dashboard run lint
npm --prefix dashboard run typecheck
npm --prefix dashboard test
npm --prefix dashboard run build
```

Use `uv run --locked --extra patchcore pytest` for frozen-backbone tests. With the native demo and Chrome running, use `cd dashboard` then `node e2e.mjs`. [Development notes](docs/development.md) cover hooks, CI and troubleshooting.

## Limitations and next steps

- Models assume the selected product category and compatible camera geometry. Grid texture, small defects and corner responses remain failure modes. Validation on new production lots, cameras and lighting is needed before operational use.
- Alarm rate measures detector activity. A reviewer must confirm whether a flagged product is defective. Collect independent labels and measure the cost of false rejects and escapes before selecting a production operating point.
- This single-worker service is designed for local demonstrations. Authentication, retention controls, TLS and multi-worker capacity planning remain deployment work.

## References and licensing

See [Roth et al. on PatchCore](https://arxiv.org/abs/2106.08265), [torchvision ResNet-18](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html) and [MVTec AD](docs/dataset.md). The dataset is licensed CC BY-NC-SA 4.0 and excluded from the repository. Review pretrained weight terms separately. The dashboard uses [Inter](https://rsms.me/inter/) via Fontsource and [Lucide](https://lucide.dev/) icons.

No project-wide source license has been selected. See [release notes](CHANGELOG.md).
