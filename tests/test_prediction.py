import json
from pathlib import Path

import numpy as np
from PIL import Image

from industrial_inspection.cli import main
from industrial_inspection.scoring import Scores, Thresholds
from industrial_inspection.visualization import comparison


def test_predict_unlabeled_png(dataset: Path, manifest: Path, tmp_path: Path) -> None:
    models = tmp_path / "models"
    main(["fit", "--root", str(dataset), "--manifest", str(manifest), "--output", str(models)])
    image = tmp_path / "unknown.png"
    Image.new("L", (10, 10), 255).save(image)
    output = tmp_path / "prediction"
    main(
        [
            "predict",
            "--model",
            str(models / "part.npz"),
            "--image",
            str(image),
            "--output",
            str(output),
        ]
    )
    batch = tmp_path / "batch"
    main(
        [
            "predict",
            "--model",
            str(models / "part.npz"),
            "--image",
            str(image),
            str(image),
            "--output",
            str(batch),
        ]
    )
    for index in ("0001", "0002"):
        assert (batch / index / "result.json").read_bytes() == (output / "result.json").read_bytes()
    result = json.loads((output / "result.json").read_text())
    assert result["category"] == "part"
    assert result["anomalous"] and result["score"] > result["thresholds"]["image"]
    assert result["flagged_pixels"] == 256 * 256
    with (
        np.load(output / "scores.npz", allow_pickle=False) as data,
        Image.open(output / "mask.png") as mask,
    ):
        np.testing.assert_array_equal(
            np.asarray(mask) == 255, data["heatmap"] > result["thresholds"]["pixel"]
        )
    with Image.open(output / "comparison.png") as panel:
        assert panel.size == (1100, 396)


def test_review_panels_show_annotation_and_only_overlay_flagged_pixels() -> None:
    rgb = np.full((256, 256, 3), 0.5, np.float32)
    heat = np.zeros((256, 256), np.float32)
    heat[10:20, 10:20] = 4
    panel = comparison(rgb, Scores(2, heat), Thresholds(image=1, pixel=2), "part", heat > 0)
    assert panel.size == (1368, 396)
    for index in (1, 3):
        assert panel.getpixel((20 + index * 268 + 12, 79 + 12)) == (255, 255, 255)
    overlay_x = 20 + 4 * 268
    assert panel.getpixel((overlay_x, 79)) == (128, 128, 128)
    assert panel.getpixel((overlay_x + 12, 79 + 12)) != (128, 128, 128)
