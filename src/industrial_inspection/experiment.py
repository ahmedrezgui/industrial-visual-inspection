"""Bind experiments to audited dataset content and record the runtime."""

import hashlib
import platform
import subprocess
import sys
from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, Field

from industrial_inspection.imaging import load_sample, resize_pair
from industrial_inspection.mvtec import DatasetConfig, Sample, Split, index_dataset


class Record(BaseModel):
    image: str
    category: str
    split: Split
    defect: str
    mask: str | None
    rgb_sha256: str
    mask_sha256: str | None


class Manifest(BaseModel):
    config: DatasetConfig
    samples: list[Record] = Field(min_length=1)


class AuditedDataset:
    """Rebuild assignments and check hashes lazily, only for the requested split."""

    def __init__(self, root: Path, manifest: Path):
        contents = manifest.read_bytes()
        self.digest = hashlib.sha256(contents).hexdigest()
        inventory = Manifest.model_validate_json(contents)
        self.config = inventory.config
        self.root = root
        self.records: dict[Sample, Record] = {}
        samples = index_dataset(root, self.config)
        for sample, record in zip(samples, inventory.samples, strict=True):
            expected_mask = sample.mask.relative_to(root).as_posix() if sample.mask else None
            if (
                sample.image.relative_to(root).as_posix() != record.image
                or sample.category != record.category
                or sample.split != record.split
                or sample.defect != record.defect
                or expected_mask != record.mask
            ):
                raise ValueError(f"Manifest assignment mismatch: {sample.image}")
            self.records[sample] = record

    def frames(
        self, category: str, split: Split, size: int
    ) -> Iterator[tuple[Sample, NDArray[np.float32], NDArray[np.bool_]]]:
        if category not in self.config.categories:
            raise ValueError(f"Unknown category: {category}")
        for sample, record in self.records.items():
            if sample.category != category or sample.split != split:
                continue
            rgb, mask = load_sample(sample)
            digest = hashlib.sha256(mask).hexdigest() if sample.mask else None
            if hashlib.sha256(rgb).hexdigest() != record.rgb_sha256 or digest != record.mask_sha256:
                raise ValueError(f"Pixels differ from audit: {record.image}")
            image, labels = resize_pair(rgb, mask, size)
            yield sample, image, labels


def runtime() -> dict[str, str]:
    """Record version information without hostnames or absolute paths."""
    info = {
        "python": platform.python_version(),
        "os": f"{platform.system()} {platform.release()}",
        "cpu": platform.processor() or platform.machine(),
        "device": "cpu",
    }
    for package in ("industrial-inspection", "numpy", "pillow", "scipy", "scikit-learn"):
        info[package] = version(package)
    if "torchvision" in sys.modules:
        import torch

        info.update(
            torch=version("torch"),
            torchvision=version("torchvision"),
            threads=str(torch.get_num_threads()),
        )
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
        dirty = subprocess.check_output(["git", "status", "--porcelain"], text=True)
        info["git"] = revision + ("-dirty" if dirty else "")
    except (FileNotFoundError, subprocess.CalledProcessError):
        info["git"] = "unavailable"
    return info
