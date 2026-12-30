# Industrial Visual Inspection

[![Quality checks](https://github.com/ahmedrezgui/industrial-visual-inspection/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmedrezgui/industrial-visual-inspection/actions/workflows/ci.yml)

**Axial** is a computer vision project for detecting unusual industrial products and locating defects using defect-free training images. It includes a CPU anomaly detector, a reproducible MVTec AD pipeline and a React image viewer with live API health.

**Offline baseline** — A spatial RGB reference detected 51 of 63 defective bottles but only 2 of 57 defective grids. Both grid alarms missed the annotated regions. [Read the evaluation and error analysis](docs/baseline.md).

The CLI runs inference and generates heatmaps, masks and overlays. The dashboard currently provides local previews and service status only.

![Axial inspection workspace showing the image viewer, empty inspection results and a live API connection](docs/workspace.png)

## Try it locally

Use Python 3.12, [uv](https://docs.astral.sh/uv/) 0.14.0, Node.js 22.18.0 and npm 10.8.1. No GPU, weights, dataset or credentials are required.

Start the API from the repository root in one terminal.

```sh
uv sync --locked
uv run --locked uvicorn industrial_inspection.api:create_app --factory --host 127.0.0.1 --port 8000
```

Start the dashboard from the repository root in a second terminal.

```sh
cd dashboard
npm ci --engine-strict
npm run dev -- --host 127.0.0.1
```

Open [Axial](http://127.0.0.1:5173). Drop one JPEG or PNG up to 10 MiB into the viewer or use **Browse files**. Review its dimensions, toggle the grid, or open full screen in a supported browser. The browser releases the preview when you remove or replace it. No image is uploaded or saved by the service.

Select **API online** to check the version and environment. If the API is unavailable, you can still preview images and retry the connection.

## Architecture

```mermaid
flowchart LR
    file[Local image] -->|Browser object URL| ui[React + TypeScript + Tailwind]
    ui -->|GET /api/v1/health| proxy[Vite proxy]
    proxy --> api[FastAPI + Pydantic]
    api -->|Status, version, environment| ui
    data[MVTec AD] --> audit[Data audit and split manifest]
    audit -->|Normal training and validation| model[Category reference and thresholds]
    model --> score[Offline scoring]
    audit -->|Official test split| score
    score --> results[Metrics and localization panels]
```

The [Python package](src/industrial_inspection/) validates configuration at startup. The [dashboard](dashboard/src/) checks the response shape before displaying the API status. The development and preview servers forward `/api` to the local service, keeping browser requests on one origin.

The [development guide](docs/development.md) covers installation, the health contract, local checks, CI and troubleshooting.

## Offline data pipeline

After [downloading and extracting MVTec AD](docs/dataset.md), run the audit from the repository root. The default dataset root is `data/mvtec_ad`. Override it with `--root` or the `MVTEC_ROOT` environment variable.

```sh
uv run --locked inspect-data
uv run --locked inspect-baseline fit --output artifacts/spatial-v1
uv run --locked inspect-baseline evaluate --models artifacts/spatial-v1 --output reports/generated/spatial-v1
```

The audit checks image and mask integrity, detects exact pixel duplicates across splits and writes a local JSON manifest. The [exploration notebook](notebooks/mvtec_eda.ipynb) examines normal training images only. The API and dashboard run independently of these files.

## MVTec AD test results

| Category | Image AUROC | Image AP | Recall | Pixel AUROC | Pixel AP |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bottle | 0.9762 | 0.9925 | 0.8095 | 0.9031 | 0.5155 |
| Grid | 0.7009 | 0.8712 | 0.0351 | 0.6389 | 0.0109 |

Each model learned a per-pixel reference from normal training images. Thresholds came from a separate normal holdout. The test set contains 161 images across two categories. Pixel metrics use 256 × 256 maps. See [single-image inference and run conditions](docs/baseline.md) and [recorded results](docs/results/spatial-rgb-v1.json).

## Limitations

The detector assumes consistent alignment and performs poorly on variable textures. It is unsuitable for automated product acceptance. The service has no inference or storage endpoints. Inspection history and production deployment are unavailable.

The dashboard uses [Inter](https://rsms.me/inter/) via Fontsource and [Lucide](https://lucide.dev/) icons.
