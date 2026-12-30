import json
from pathlib import Path

import pytest
from PIL import Image

from industrial_inspection.audit import audit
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


@pytest.fixture
def manifest(dataset: Path, tmp_path: Path) -> Path:
    path = tmp_path / "manifest.json"
    contents = audit(dataset, DatasetConfig(categories=("part",)))
    path.write_text(json.dumps(contents), encoding="utf-8")
    return path
