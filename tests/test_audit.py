import json
from pathlib import Path

import pytest
from PIL import Image

from industrial_inspection.audit import audit, main
from industrial_inspection.mvtec import DatasetConfig


@pytest.fixture
def dataset(tmp_path: Path) -> Path:
    root = tmp_path / "images"
    for folder, values in {
        "train/good": [10, 20, 30],
        "test/good": [40],
        "test/dent": [50],
        "ground_truth/dent": [255],
    }.items():
        directory = root / "part" / folder
        directory.mkdir(parents=True)
        for i, value in enumerate(values):
            suffix = "_mask" if folder.startswith("ground_truth") else ""
            Image.new("L", (12, 7), value).save(directory / f"{i:03}{suffix}.png")
    return root


def test_cli_reproduces_portable_manifest(
    dataset: Path,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    config = tmp_path / "config.toml"
    config.write_text('categories = ["part"]', encoding="utf-8")
    output = tmp_path / "results" / "manifest.json"
    args = ["--output", str(output), "--config", str(config)]
    monkeypatch.setenv("MVTEC_ROOT", str(dataset))
    main(args)
    first = output.read_bytes()
    main([*args, "--root", str(dataset)])
    assert output.read_bytes() == first
    manifest = json.loads(first)
    assert manifest["counts"]["part"] == {
        "train/good": 2,
        "validation/good": 1,
        "test/good": 1,
        "test/dent": 1,
    }
    assert manifest["width_height"] == {"part": [12, 7]}
    assert len(manifest["samples"]) == 5
    assert all(row["image"].startswith("part/") for row in manifest["samples"])
    dent = next(row for row in manifest["samples"] if row["mask"])
    assert dent["mask"] == "part/ground_truth/dent/000_mask.png"
    assert len(dent["mask_sha256"]) == 64


def test_rejects_cross_split_pixel_duplicates(dataset: Path) -> None:
    Image.new("RGB", (12, 7), (10, 10, 10)).save(dataset / "part/test/good/000.png")
    with pytest.raises(ValueError, match="Duplicate across splits"):
        audit(dataset, DatasetConfig(categories=("part",)))


def test_inconsistent_resolution(dataset: Path) -> None:
    Image.new("L", (7, 12), 50).save(dataset / "part/test/good/000.png")
    with pytest.raises(ValueError, match="Inconsistent dimensions"):
        audit(dataset, DatasetConfig(categories=("part",)))


def test_failed_audit_preserves_existing_output(tmp_path: Path) -> None:
    output = tmp_path / "prior.json"
    output.write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        main(["--root", str(tmp_path / "missing"), "--output", str(output)])
    assert error.value.code == 2
    assert output.read_text(encoding="utf-8") == "{}"
