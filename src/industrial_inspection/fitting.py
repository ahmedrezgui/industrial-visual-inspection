"""Fit and persist a reference model and its validation-only operating point."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from zipfile import BadZipFile

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from industrial_inspection.baseline import BaselineConfig, Reference
from industrial_inspection.experiment import AuditedDataset, runtime
from industrial_inspection.mvtec import Category, DatasetConfig
from industrial_inspection.scoring import Thresholds, calibrate


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    method: Literal["spatial-rgb-v1"]
    category: Category
    dataset: DatasetConfig
    manifest_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    config: BaselineConfig
    thresholds: Thresholds
    train_count: int = Field(ge=2)
    validation_count: int = Field(ge=1)
    validation_alarms: int = Field(ge=0)
    runtime: dict[str, str]


@dataclass(frozen=True)
class Model:
    reference: Reference
    metadata: Metadata

    def save(self, path: Path) -> None:
        """Store numeric arrays and versioned JSON together, without pickle."""
        with path.open("xb") as target:
            np.savez_compressed(
                target,
                mean=self.reference.mean,
                scale=self.reference.scale,
                metadata=self.metadata.model_dump_json(),
            )

    @classmethod
    def load(cls, path: Path) -> "Model":
        try:
            with np.load(path, allow_pickle=False) as data:
                metadata = Metadata.model_validate_json(data["metadata"].item())
                reference = Reference(metadata.config, data["mean"], data["scale"])
        except (BadZipFile, KeyError, TypeError, ValueError, EOFError) as exc:
            raise ValueError(f"Invalid baseline artifact {path}: {exc}") from exc
        return cls(reference, metadata)


def fit(dataset: AuditedDataset, category: str, config: BaselineConfig) -> Model:
    train = dataset.frames(category, "train", config.size)
    reference = Reference.fit(config, (image for _, image, _ in train))
    validation = dataset.frames(category, "validation", config.size)
    scores = [reference.score(image) for _, image, _ in validation]
    thresholds = calibrate(config, scores)
    return Model(
        reference,
        Metadata(
            method="spatial-rgb-v1",
            category=category,
            dataset=dataset.config,
            manifest_sha256=dataset.digest,
            config=config,
            thresholds=thresholds,
            train_count=sum(s.category == category and s.split == "train" for s in dataset.records),
            validation_count=len(scores),
            validation_alarms=sum(thresholds.decision(score) for score in scores),
            runtime=runtime(),
        ),
    )


def fit_all(dataset: AuditedDataset, config_path: Path, output: Path) -> None:
    with config_path.open("rb") as source:
        config = BaselineConfig.model_validate(tomllib.load(source))
    output.mkdir(parents=True, exist_ok=False)
    for category in dataset.config.categories:
        model = fit(dataset, category, config)
        model.save(output / f"{category}.npz")
        print(model.metadata.model_dump_json(indent=2))
