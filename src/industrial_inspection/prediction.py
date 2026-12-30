"""Single-file inference with a fitted baseline."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

from industrial_inspection.baseline import Scores
from industrial_inspection.fitting import Model
from industrial_inspection.imaging import read_rgb, resize_rgb
from industrial_inspection.visualization import comparison


def decision_record(model: Model, scores: Scores) -> dict:
    meta = model.metadata
    return {
        "category": meta.category,
        "method": meta.method,
        "score": scores.image,
        "anomalous": meta.thresholds.decision(scores),
        "thresholds": meta.thresholds.model_dump(),
        "flagged_pixels": int(np.count_nonzero(meta.thresholds.mask(scores))),
    }


def predict_file(model: Model, image: Path, output: Path) -> None:
    frame = resize_rgb(read_rgb(image), model.metadata.config.size)
    scores = model.reference.score(frame)
    meta = model.metadata
    result = json.dumps(decision_record(model, scores), indent=2, allow_nan=False)
    output.mkdir(parents=True, exist_ok=False)
    (output / "result.json").write_text(result + "\n", encoding="utf-8")
    np.savez_compressed(output / "scores.npz", heatmap=scores.heatmap)
    Image.fromarray(meta.thresholds.mask(scores)).convert("L").save(output / "mask.png")
    comparison(frame, scores, meta.thresholds, meta.category).save(output / "comparison.png")
    print(result)
