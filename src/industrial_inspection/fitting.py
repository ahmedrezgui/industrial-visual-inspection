"""Fit and persist a reference model and its validation-only operating point."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from zipfile import BadZipFile

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from industrial_inspection.baseline import BaselineConfig, Reference
from industrial_inspection.experiment import AuditedDataset, runtime
from industrial_inspection.mvtec import Category, DatasetConfig
from industrial_inspection.patchcore import WEIGHTS_SHA256, Extractor, PatchConfig, PatchCore
from industrial_inspection.scoring import Thresholds, calibrate


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    method: Literal["spatial-rgb-v1", "patchcore-r18-v1"]
    category: Category
    dataset: DatasetConfig
    manifest_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    config: BaselineConfig | PatchConfig
    weights_sha256: str | None = None
    thresholds: Thresholds
    train_count: int = Field(ge=2)
    validation_count: int = Field(ge=1)
    validation_alarms: int = Field(ge=0)
    runtime: dict[str, str]

    @model_validator(mode="after")
    def validate_method(self):
        advanced = isinstance(self.config, PatchConfig)
        if advanced != (self.method == "patchcore-r18-v1") or self.weights_sha256 != (
            WEIGHTS_SHA256 if advanced else None
        ):
            raise ValueError("Method, configuration and backbone must agree")
        return self


@dataclass(frozen=True)
class Model:
    reference: Reference | PatchCore
    metadata: Metadata

    def save(self, path: Path) -> None:
        """Store numeric arrays and versioned JSON together, without pickle."""
        with path.open("xb") as target:
            np.savez_compressed(
                target,
                **(
                    {"bank": self.reference.bank}
                    if isinstance(self.reference, PatchCore)
                    else {"mean": self.reference.mean, "scale": self.reference.scale}
                ),
                metadata=self.metadata.model_dump_json(),
            )

    @classmethod
    def load(cls, path: Path, extract: Extractor | None = None) -> "Model":
        try:
            with np.load(path, allow_pickle=False) as data:
                metadata = Metadata.model_validate_json(data["metadata"].item())
                if isinstance(metadata.config, PatchConfig):
                    if extract is None:
                        raise ValueError("PatchCore requires a feature extractor")
                    reference = PatchCore(metadata.config, data["bank"], extract)
                else:
                    reference = Reference(metadata.config, data["mean"], data["scale"])
        except (BadZipFile, KeyError, TypeError, ValueError, EOFError) as exc:
            raise ValueError(f"Invalid baseline or PatchCore artifact {path}: {exc}") from exc
        return cls(reference, metadata)


def fit(
    dataset: AuditedDataset,
    category: str,
    config: BaselineConfig | PatchConfig,
    extract: Extractor | None = None,
) -> Model:
    train = dataset.frames(category, "train", config.size)
    images = (image for _, image, _ in train)
    advanced = isinstance(config, PatchConfig)
    if advanced:
        if extract is None:
            raise ValueError("PatchCore requires a feature extractor")
        reference = PatchCore.fit(config, images, extract)
    else:
        reference = Reference.fit(config, images)
    validation = dataset.frames(category, "validation", config.size)
    scores = [reference.score(image) for _, image, _ in validation]
    thresholds = calibrate(config, scores)
    return Model(
        reference,
        Metadata(
            method="patchcore-r18-v1" if advanced else "spatial-rgb-v1",
            weights_sha256=WEIGHTS_SHA256 if advanced else None,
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


def fit_all(
    dataset: AuditedDataset, config_path: Path, output: Path, extract: Extractor | None = None
) -> None:
    with config_path.open("rb") as source:
        config = (PatchConfig if extract else BaselineConfig).model_validate(tomllib.load(source))
    output.mkdir(parents=True, exist_ok=False)
    for category in dataset.config.categories:
        model = fit(dataset, category, config, extract)
        model.save(output / f"{category}.npz")
        print(model.metadata.model_dump_json(indent=2))
