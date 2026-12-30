"""PatchCore variant with a bounded candidate pool and a projected greedy coreset."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import numpy as np
from PIL import Image
from pydantic import Field, model_validator
from scipy.ndimage import gaussian_filter

from industrial_inspection.scoring import FloatArray, Scores, ScoringConfig, aggregate, check_image

WEIGHTS_SHA256 = "f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec"
Extractor = Callable[[FloatArray], FloatArray]
CHANNELS = 128 + 256
STRIDE = 8


class PatchConfig(ScoringConfig):
    seed: int = Field(ge=0)
    candidates_per_image: int = Field(ge=1)
    bank_size: int = Field(ge=1)
    projection_dim: int = Field(ge=1, le=CHANNELS)
    smoothing_sigma: float = Field(ge=0)

    @model_validator(mode="after")
    def check_grid(self) -> Self:
        if self.size % 16 or self.candidates_per_image > (self.size // STRIDE) ** 2:
            raise ValueError("Use a multiple of 16 and sample at most one full patch grid")
        return self


def coreset(candidates: FloatArray, count: int, dim: int, rng: np.random.Generator) -> FloatArray:
    """Choose farthest-first centers in projected space, returning original descriptors."""
    if count > len(candidates) or count < 1:
        raise ValueError("Bank size must be between one and the candidate count")
    projection = rng.standard_normal((candidates.shape[1], dim), dtype=np.float32)
    points = candidates @ projection
    nearest = np.full(len(points), np.inf, dtype=np.float32)
    selected = np.empty(count, dtype=np.intp)
    index = int(rng.integers(len(points)))
    for i in range(count):
        selected[i] = index
        delta = points - points[index]
        distance = np.einsum("ij,ij->i", delta, delta)
        np.minimum(nearest, distance, out=nearest)
        # Exclude this row even when several candidates have identical descriptors.
        nearest[index] = -1
        index = int(nearest.argmax())
    return candidates[selected]


def nearest_distances(queries: FloatArray, bank: FloatArray) -> FloatArray:
    """Exact Euclidean 1-NN search in chunks, without an N x M x D tensor."""
    norms = np.einsum("ij,ij->i", bank, bank)
    result = np.empty(len(queries), dtype=np.float32)
    for start in range(0, len(queries), 256):
        block = queries[start : start + 256]
        distances = block @ bank.T
        distances *= -2
        distances += norms
        distances += np.einsum("ij,ij->i", block, block)[:, None]
        result[start : start + len(block)] = np.sqrt(np.maximum(distances.min(axis=1), 0))
    return result


def _patches(extract: Extractor, rgb: FloatArray, size: int) -> FloatArray:
    check_image(rgb, size)
    grid = extract(rgb)
    if grid.shape != (size // STRIDE, size // STRIDE, CHANNELS) or grid.dtype != np.float32:
        raise ValueError("Unexpected ResNet-18 patch grid")
    if not np.isfinite(grid).all():
        raise ValueError("Non-finite patch descriptors")
    return grid.reshape(-1, CHANNELS)


@dataclass(frozen=True)
class PatchCore:
    config: PatchConfig
    bank: FloatArray
    extract: Extractor

    def __post_init__(self) -> None:
        if self.bank.shape != (self.config.bank_size, CHANNELS) or self.bank.dtype != np.float32:
            raise ValueError("Invalid patch bank dimensions or dtype")
        if not np.isfinite(self.bank).all():
            raise ValueError("Non-finite memory bank")

    @classmethod
    def fit(cls, config: PatchConfig, images: Iterable[FloatArray], extract: Extractor) -> Self:
        rng = np.random.default_rng(config.seed)
        candidates = []
        for image in images:
            patches = _patches(extract, image, config.size)
            indices = rng.choice(len(patches), config.candidates_per_image, replace=False)
            candidates.append(patches[indices])
        if len(candidates) < 2:
            raise ValueError("Fit requires at least two training images")
        bank = coreset(np.concatenate(candidates), config.bank_size, config.projection_dim, rng)
        return cls(config, bank, extract)

    def score(self, rgb: FloatArray) -> Scores:
        size = self.config.size
        features = _patches(self.extract, rgb, size)
        grid = nearest_distances(features, self.bank).reshape(size // STRIDE, size // STRIDE)
        upsampled = Image.fromarray(grid).resize((size, size), Image.Resampling.BILINEAR)
        heatmap = gaussian_filter(np.asarray(upsampled), sigma=self.config.smoothing_sigma)
        return aggregate(heatmap, self.config)


def load_extractor(path: Path) -> Extractor:
    try:
        import torch
        from threadpoolctl import threadpool_limits

        from industrial_inspection.features import ResNet18Patches
    except ImportError as exc:
        raise ValueError("Install the patchcore extra") from exc
    torch.set_num_threads(2)
    threadpool_limits(limits=2, user_api="blas")
    return ResNet18Patches.load(path)
