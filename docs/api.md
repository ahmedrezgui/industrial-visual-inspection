# Inspect an image

## Local demo

From a fresh checkout run `uv sync --locked` and `uv run --locked python scripts/demo.py` once. The script generates original synthetic flange images, audits the split and fits a real spatial detector. It refuses to overwrite an existing directory. Pass `--output` to choose a new one. This exercise demonstrates the workflow only.

Set `INSPECTION_MODELS_DIR=artifacts/demo/models` before starting the [API and dashboard](../README.md#try-it-locally). In PowerShell use `$env:INSPECTION_MODELS_DIR="artifacts/demo/models"`. In a POSIX shell use `export INSPECTION_MODELS_DIR=artifacts/demo/models`.

1. Browse to `artifacts/demo/images/synthetic_flange/test/good/clean.png`. Choose the synthetic flange detector and run inspection.
2. Replace it with `test/gouge/gouge.png` from the same category. Compare the original, overlay, heatmap and binary mask. The score is a distance statistic. The image decision uses strict exceedance of its calibrated threshold. The independent pixel threshold controls which pixels appear in the overlay.
3. With Chrome installed, run `cd dashboard` then `node e2e.mjs` against both running servers to repeat this check. Set `APP_URL` for another dashboard URL. The Vite proxy reads `API_URL` at server launch.

## HTTP contract

See [interactive schemas](http://127.0.0.1:8000/api/docs). Use a trusted local network. There is no authentication or TLS termination.

```sh
curl http://127.0.0.1:8000/api/v1/models
curl -f -H "Content-Type: image/png" --data-binary @artifacts/demo/images/synthetic_flange/test/gouge/gouge.png "http://127.0.0.1:8000/api/v1/predict?model=synthetic_flange%2Fspatial-rgb-v1" -o result.json
```

The catalog lists IDs, artifact digests, resolution and thresholds. Send the raw file with the URL-encoded catalog ID. Only opaque, single-frame PNG or JPEG files up to 10 MiB and 12 million pixels are accepted. The service honors EXIF orientation, converts to RGB and resizes to the fitted square grid. Heatmap, mask and overlay are PNG data URLs at that resolution. The display scale runs from zero to twice the pixel threshold (one for a zero threshold). The API discards image bytes and maps after the request.

Failures include a numeric `status` and a `message`. Check for an empty body (400), unknown detector (404), oversized request (413), unsupported MIME type (415), invalid image (422) and busy or unloaded service (503). A worker admits one inspection at a time. Health describes the process independently of model availability.

## History and analytics

The API writes successful decisions to SQLite at `artifacts/inspections.sqlite3`. Override `INSPECTION_DATABASE` to isolate a demo or use a separate local volume. Each run creates a new event, including repeated inspections of the same image. Records persist until the operator removes the database with the service stopped. There is no automatic expiry. Timestamps are UTC and the dashboard displays local time.

- `GET /api/v1/history?limit=20&offset=0` returns newest decisions and summary counts over the entire filtered selection. Set `model` to an identity from the returned detectors list, including its artifact digest. Optionally set `alarm=true` or `alarm=false`. Limit is 1–100.
- `GET /api/v1/history.csv` exports up to 10,000 rows using the same model and alarm filters. Keep exports private.
- The alarm rate is the share of inspected images above their respective image thresholds. Distribution bins end at 0.5, 1 and 1.5 times the threshold, with equality in the lower bin. No ground truth is collected. An alarm rate cannot estimate recall or confirmed scrap rate.
- **Models** reads the published MVTec AD summaries bundled at dashboard build time. Those results are independent of the installed artifacts and live history.

## Load your own models

Point the directory at trusted fitted NPZ archives, one per method and category, optionally in subdirectories. Keep prediction outputs separate. Omit this setting for preview only. Configured directories must contain valid models. Restart after changes. For [PatchCore](patchcore.md), also set `INSPECTION_WEIGHTS` to the verified checkpoint path and add `--extra patchcore` to the uv invocation before `uvicorn`. The extractor is shared across categories.

For offline batch scoring, give either CLI multiple PNG paths after `predict --image`. Specify one `--model` and a new `--output` directory. Numbered subfolders follow argument order. Inference stops at the first invalid file. Earlier outputs remain available.
