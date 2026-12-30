"""Evaluate frozen model artifacts on the original test partition."""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from industrial_inspection.experiment import AuditedDataset, runtime
from industrial_inspection.fitting import Model
from industrial_inspection.metrics import binary_metrics
from industrial_inspection.patchcore import Extractor
from industrial_inspection.prediction import decision_record
from industrial_inspection.visualization import comparison


def evaluate_category(
    dataset: AuditedDataset,
    path: Path,
    category: str,
    output: Path,
    extract: Extractor | None = None,
) -> dict:
    model = Model.load(path, extract)
    meta = model.metadata
    if meta.category != category or meta.manifest_sha256 != dataset.digest:
        raise ValueError(f"Model category or manifest mismatch: {category}")

    records = []
    maps, masks, predicted = [], [], []
    elapsed_ms = []
    groups: dict[str, Counter[str]] = defaultdict(Counter)
    output.mkdir(parents=True, exist_ok=False)
    for sample, image, truth in dataset.frames(category, "test", meta.config.size):
        start = perf_counter_ns()
        scores = model.reference.score(image)
        elapsed_ms.append((perf_counter_ns() - start) / 1e6)
        decision = decision_record(model, scores)
        alarm = decision["anomalous"]
        outcome = ("t" if alarm == sample.anomalous else "f") + ("p" if alarm else "n")
        groups[sample.defect][outcome] += 1

        mask = meta.thresholds.mask(scores)
        masks.append(truth)
        predicted.append(mask)
        maps.append(scores.heatmap)
        panel = comparison(image, scores, meta.thresholds, category, truth)
        name = f"{outcome}_{sample.defect}_{sample.image.stem}.png"
        panel.save(output / name)
        records.append(
            {
                "image": dataset.records[sample].image,
                "defect": sample.defect,
                "anomalous": sample.anomalous,
                "alarm": alarm,
                "outcome": outcome,
                "score": scores.image,
                "defect_pixels": int(truth.sum()),
                "flagged_pixels": decision["flagged_pixels"],
                "intersection_pixels": int(np.count_nonzero(mask & truth)),
                "panel": name,
            }
        )

    image_metrics = binary_metrics(
        np.array([row["anomalous"] for row in records]),
        np.array([row["score"] for row in records]),
        np.array([row["alarm"] for row in records]),
    )
    pixel_metrics = binary_metrics(np.stack(masks), np.stack(maps), np.stack(predicted))
    return {
        "model": meta.model_dump(mode="json"),
        "artifact_bytes": path.stat().st_size,
        "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "image": image_metrics,
        "pixel": pixel_metrics,
        "score_only_ms": {
            "median": float(np.median(elapsed_ms)),
            "p95": float(np.percentile(elapsed_ms, 95)),
        },
        "by_defect": groups,
        "samples": records,
    }


def evaluate(
    dataset: AuditedDataset, models: Path, output: Path, extract: Extractor | None = None
) -> None:
    """Write one report after every selected category has succeeded."""
    output.mkdir(parents=True, exist_ok=False)
    categories = {}
    for category in dataset.config.categories:
        path = models / f"{category}.npz"
        result = evaluate_category(dataset, path, category, output / category, extract)
        categories[category] = result
        print(category, json.dumps({"image": result["image"], "pixel": result["pixel"]}))
    report = {"split": "test", "runtime": runtime(), "categories": categories}
    (output / "metrics.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
