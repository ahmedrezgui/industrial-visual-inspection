import json
from pathlib import Path

import pytest

from industrial_inspection.cli import main
from industrial_inspection.evaluation import evaluate
from industrial_inspection.experiment import AuditedDataset
from industrial_inspection.fitting import Model


@pytest.fixture
def models(dataset: Path, manifest: Path, tmp_path: Path) -> Path:
    path = tmp_path / "models"
    main(["fit", "--root", str(dataset), "--manifest", str(manifest), "--output", str(path)])
    return path


def test_evaluation_uses_frozen_test_decisions(
    dataset: Path,
    manifest: Path,
    models: Path,
    tmp_path: Path,
) -> None:
    for path in (dataset / "part/train/good").glob("*.png"):
        path.write_bytes(b"must not reload for evaluation")
    output = tmp_path / "evaluation"
    artifact = models / "part.npz"
    original = artifact.read_bytes()
    main(
        [
            "evaluate",
            "--root",
            str(dataset),
            "--manifest",
            str(manifest),
            "--models",
            str(models),
            "--output",
            str(output),
        ]
    )
    assert artifact.read_bytes() == original
    report = json.loads((output / "metrics.json").read_text())
    assert report["split"] == "test"
    result = report["categories"]["part"]
    assert result["model"] == Model.load(artifact).metadata.model_dump(mode="json")
    assert result["image"]["auroc"] == 1
    assert result["pixel"]["ap"] == 1
    assert result["image"]["tp"] == 1
    assert result["pixel"]["tp"] == 256**2
    assert len(result["samples"]) == 2
    for row in result["samples"]:
        assert row["image"].startswith("part/test/")
        assert (output / "part" / row["panel"]).is_file()


def test_evaluation_rejects_other_manifest(
    dataset: Path,
    manifest: Path,
    models: Path,
    tmp_path: Path,
) -> None:
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="manifest mismatch"):
        evaluate(AuditedDataset(dataset, manifest), models, tmp_path / "review")
