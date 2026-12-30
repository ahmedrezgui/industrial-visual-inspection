"""Index the original MVTec AD layout without decoding any images."""

import hashlib
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
Split = Literal["train", "validation", "test"]


class DatasetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    categories: tuple[Category, ...] = Field(min_length=1)
    validation_fraction: float = Field(default=0.2, gt=0, lt=1, strict=True)
    seed: int = Field(default=42, ge=0, strict=True)

    @field_validator("categories")
    @classmethod
    def distinct_categories(cls, names: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(names)) != len(names):
            raise ValueError("Duplicate categories")
        return names

    @classmethod
    def from_toml(cls, path: Path) -> "DatasetConfig":
        with path.open("rb") as source:
            return cls.model_validate(tomllib.load(source))


@dataclass(frozen=True)
class Sample:
    category: str
    split: Split
    defect: str
    image: Path
    mask: Path | None = None

    @property
    def anomalous(self) -> bool:
        return self.defect != "good"


def _entries(directory: Path, *, folders: bool) -> list[Path]:
    if not directory.is_dir():
        raise ValueError(f"Missing directory: {directory}")
    paths = sorted(p for p in directory.iterdir() if not p.name.startswith("."))
    if not paths:
        raise ValueError(f"Empty directory: {directory}")
    for path in paths:
        valid = path.is_dir() if folders else path.is_file() and path.suffix == ".png"
        if not valid or path.is_symlink():
            raise ValueError(f"Unexpected entry: {path}")
    return paths


def _normal_samples(category: Path, config: DatasetConfig) -> list[Sample]:
    train = category / "train"
    if [p.name for p in _entries(train, folders=True)] != ["good"]:
        raise ValueError(f"Only good images allowed in {train}")
    paths = _entries(train / "good", folders=False)
    if len(paths) < 2:
        raise ValueError(f"Need at least two training images in {train}")

    def rank(path: Path) -> bytes:
        key = f"{config.seed}/{category.name}/{path.name}"
        return hashlib.sha256(key.encode()).digest()

    count = min(len(paths) - 1, max(1, round(len(paths) * config.validation_fraction)))
    holdout = set(sorted(paths, key=rank)[:count])
    return [
        Sample(category.name, "validation" if path in holdout else "train", "good", path)
        for path in paths
    ]


def _test_samples(category: Path) -> list[Sample]:
    groups = _entries(category / "test", folders=True)
    defects = {path.name for path in groups}
    if "good" not in defects or len(defects) < 2:
        raise ValueError(f"Expected good and defective test groups in {category}")
    truth = category / "ground_truth"
    mask_dirs = _entries(truth, folders=True)
    if {path.name for path in mask_dirs} != defects - {"good"}:
        raise ValueError(f"Mask folders do not match test defects: {truth}")
    masks = {mask for folder in mask_dirs for mask in _entries(folder, folders=False)}

    samples = []
    for group in groups:
        for path in _entries(group, folders=False):
            mask = None
            if group.name != "good":
                mask = truth / group.name / f"{path.stem}_mask.png"
                if mask not in masks:
                    raise ValueError(f"Missing mask: {mask}")
                masks.remove(mask)
            samples.append(Sample(category.name, "test", group.name, path, mask))
    if masks:
        raise ValueError(f"Orphan mask: {min(masks)}")
    return samples


def index_dataset(root: Path, config: DatasetConfig) -> list[Sample]:
    """Split normal training data independently per category and preserve the official test set."""
    samples = []
    for name in config.categories:
        category = root / name
        samples.extend(_normal_samples(category, config))
        samples.extend(_test_samples(category))
    return samples
