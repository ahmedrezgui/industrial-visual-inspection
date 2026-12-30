from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from industrial_inspection.mvtec import DatasetConfig, index_dataset


def make_layout(root: Path, category: str) -> None:
    for folder, count in {
        "train/good": 10,
        "test/good": 1,
        "test/crack": 2,
        "ground_truth/crack": 2,
    }.items():
        directory = root / category / folder
        directory.mkdir(parents=True)
        suffix = "_mask" if folder.startswith("ground_truth") else ""
        for i in range(count):
            (directory / f"{i:03}{suffix}.png").touch()


@pytest.fixture
def root(tmp_path: Path) -> Path:
    make_layout(tmp_path, "bottle")
    return tmp_path


def test_holdout_is_repeatable_and_independent_of_other_categories(root: Path) -> None:
    config = DatasetConfig(categories=("bottle",))
    samples = index_dataset(root, config)
    assert Counter(s.split for s in samples) == {"train": 8, "validation": 2, "test": 3}
    assert len({s.image for s in samples}) == len(samples)
    assert all((s.split == "test") == (s.image.parent.parent.name == "test") for s in samples)
    assert all(not s.anomalous for s in samples if s.split != "test")
    make_layout(root, "grid")
    expanded = index_dataset(root, DatasetConfig(categories=("grid", "bottle")))
    assert [s for s in expanded if s.category == "bottle"] == samples
    assert index_dataset(root, DatasetConfig(categories=("bottle",), seed=1)) != samples


def test_mask_pairing_uses_defect_and_stem(root: Path) -> None:
    samples = index_dataset(root, DatasetConfig(categories=("bottle",)))
    for sample in samples:
        if sample.anomalous:
            expected = root / "bottle/ground_truth/crack" / f"{sample.image.stem}_mask.png"
            assert sample.mask == expected
        else:
            assert sample.mask is None


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ("train/crack", "Only good"),
        ("test/good/nested", "Unexpected entry"),
        ("ground_truth/extra", "Mask folders"),
    ],
)
def test_invalid_folders(root: Path, entry: str, message: str) -> None:
    (root / "bottle" / entry).mkdir()
    with pytest.raises(ValueError, match=message):
        index_dataset(root, DatasetConfig(categories=("bottle",)))


def test_missing_and_orphan_masks(root: Path) -> None:
    masks = root / "bottle/ground_truth/crack"
    config = DatasetConfig(categories=("bottle",))
    (masks / "extra.png").touch()
    with pytest.raises(ValueError, match="Orphan mask"):
        index_dataset(root, config)
    (masks / "000_mask.png").unlink()
    with pytest.raises(ValueError, match="Missing mask"):
        index_dataset(root, config)


@pytest.mark.parametrize(
    "overrides",
    [
        {"categories": []},
        {"categories": ["../grid"]},
        {"categories": ["grid", "grid"]},
        {"seed": True},
        {"validation_fraction": 1},
        {"typo": 0},
    ],
)
def test_invalid_config(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        DatasetConfig.model_validate({"categories": ["grid"], **overrides})


def test_checked_in_config() -> None:
    config = DatasetConfig.from_toml(Path(__file__).parents[1] / "configs/mvtec.toml")
    assert config.categories == ("bottle", "grid")
