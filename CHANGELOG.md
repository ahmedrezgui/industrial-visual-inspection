# Release notes

## 0.1.0

Initial local inspection release candidate for Python 3.12 and Node 22.18.

- Fit a spatial reference or a frozen ResNet-18 PatchCore variant on audited normal images. Compare paired predictions and benchmark CPU inference.
- Inspect PNG and JPEG files through FastAPI and React. Review masks, overlays and image scores. Run ordered PNG batches offline.
- Filter SQLite history, export decisions and review alarm distributions alongside separate measured model evaluations.
- Run the synthetic flange demo locally or in Docker Compose. Use Chrome for the end-to-end smoke test.

[Setup and limitations](README.md) · [API and retention](docs/api.md) · [Container deployment](docs/deployment.md)

The package excludes datasets, checkpoints and fitted category archives. The Compose build creates a synthetic model. The API is unauthenticated and intended for local use.
