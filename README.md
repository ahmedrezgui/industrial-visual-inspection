# Industrial Visual Inspection

[![Quality checks](https://github.com/ahmedrezgui/industrial-visual-inspection/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmedrezgui/industrial-visual-inspection/actions/workflows/ci.yml)

**Axial** is a visual inspection workspace for reviewing product images. The engineering goal is to flag unusual parts and locate surface defects, including defects with few labeled examples.

**Current scope** — Local image preview, live API health and a reproducible MVTec AD data pipeline. No model is connected. The workspace makes no pass/fail decisions.

The [dataset guide](docs/dataset.md) covers the verified bottle and grid subset, split policy and training-only analysis. The audit checked 634 images and 120 masks. These counts describe data coverage, not prediction accuracy.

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
```

The [Python package](src/industrial_inspection/) validates configuration at startup. The [dashboard](dashboard/src/) checks the response shape before displaying the API status. The development and preview servers forward `/api` to the local service, keeping browser requests on one origin.

The [development guide](docs/development.md) covers installation, the health contract, local checks, CI and troubleshooting.

## Offline data pipeline

After [downloading and extracting MVTec AD](docs/dataset.md), run the audit from the repository root. The default dataset root is `data/mvtec_ad`. Override it with `--root` or the `MVTEC_ROOT` environment variable.

```sh
uv run --locked inspect-data
```

The audit checks image and mask integrity, detects exact pixel duplicates across splits and writes a local JSON manifest. The [exploration notebook](notebooks/mvtec_eda.ipynb) examines normal training images only. The API and dashboard run independently of these files.

## Limitations

The service only reports process health. It has no inference or image storage endpoints. There is no inspection history, benchmark evaluation or production deployment. A UI preview cannot establish product quality.

The dashboard uses [Inter](https://rsms.me/inter/) via Fontsource and [Lucide](https://lucide.dev/) icons.
