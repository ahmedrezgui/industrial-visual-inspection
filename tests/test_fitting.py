import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from industrial_inspection.cli import main
from industrial_inspection.experiment import AuditedDataset
from industrial_inspection.fitting import Model


def test_fit_does_not_read_test_pixels(dataset: Path, manifest: Path, tmp_path: Path) -> None:
    (dataset / "part/test/good/000.png").write_bytes(b"unreadable")
    output = tmp_path / "models"
    args = ["fit", "--root", str(dataset), "--manifest", str(manifest), "--output", str(output)]
    main(args)
    model = Model.load(output / "part.npz")
    assert model.metadata.train_count == 2
    assert model.metadata.validation_count == 1
    assert model.metadata.validation_alarms == 0
    data = AuditedDataset(dataset, manifest)
    assert model.metadata.manifest_sha256 == data.digest
    _, frame, _ = next(data.frames("part", "validation", model.metadata.config.size))
    scores = model.reference.score(frame)
    assert scores.image == model.metadata.thresholds.image
    assert not model.metadata.thresholds.mask(scores).any()
    model.save(tmp_path / "copy.npz")
    copy = Model.load(tmp_path / "copy.npz")
    np.testing.assert_array_equal(scores.heatmap, copy.reference.score(frame).heatmap)
    assert copy.metadata == model.metadata
    with pytest.raises(SystemExit):
        main(args)


def test_drift_and_split_tampering(dataset: Path, manifest: Path) -> None:
    data = AuditedDataset(dataset, manifest)
    sample = next(s for s in data.records if s.split == "train")
    Image.new("L", (12, 7), 100).save(sample.image)
    with pytest.raises(ValueError, match="Pixels differ"):
        list(data.frames("part", "train", 16))
    obj = json.loads(manifest.read_bytes())
    obj["samples"][0]["split"] = "test"
    manifest.write_text(json.dumps(obj))
    with pytest.raises(ValueError, match="assignment mismatch"):
        AuditedDataset(dataset, manifest)


def test_invalid_artifact(tmp_path: Path) -> None:
    path = tmp_path / "part.npz"
    np.savez(path, mean=np.zeros((3, 3)))
    with pytest.raises(ValueError, match="Invalid baseline"):
        Model.load(path)
