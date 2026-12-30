"""Category-specific, spatially aligned RGB reference model."""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Self

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.ndimage import uniform_filter

FloatArray = NDArray[np.float32]


class BaselineConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)

    size: int = Field(ge=8, le=1024)
    std_floor: float = Field(gt=0, le=1)
    window: int = Field(ge=1)
    top_fraction: float = Field(gt=0, le=1)
    image_quantile: float = Field(gt=0, lt=1)
    pixel_quantile: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def check_window(self) -> Self:
        if self.window > self.size or self.window % 2 == 0:
            raise ValueError("Use an odd smoothing window no larger than the image")
        return self


@dataclass(frozen=True)
class Scores:
    image: float
    heatmap: FloatArray


def _check_image(rgb: FloatArray, size: int) -> None:
    if rgb.shape != (size, size, 3) or rgb.dtype != np.float32:
        raise ValueError(f"Expected float32 RGB with shape ({size}, {size}, 3)")
    if not (rgb.min() >= 0 and rgb.max() <= 1):
        raise ValueError("Expected finite values in [0, 1]")


@dataclass(frozen=True)
class Reference:
    config: BaselineConfig
    mean: FloatArray
    scale: FloatArray

    def __post_init__(self) -> None:
        _check_image(self.mean, self.config.size)
        _check_image(self.scale, self.config.size)
        if self.scale.min() < self.config.std_floor:
            raise ValueError("Invalid reference scale")

    @classmethod
    def fit(cls, config: BaselineConfig, images: Iterable[FloatArray]) -> Self:
        """Welford updates keep memory independent of the number of training frames."""
        mean = np.zeros((config.size, config.size, 3), dtype=np.float64)
        m2 = np.zeros_like(mean)
        count = 0
        for count, rgb in enumerate(images, start=1):
            _check_image(rgb, config.size)
            delta = rgb - mean
            mean += delta / count
            m2 += delta * (rgb - mean)
        if count < 2:
            raise ValueError("Fit requires at least two training images")
        scale = np.maximum(np.sqrt(m2 / count), config.std_floor)
        return cls(config, mean.astype(np.float32), scale.astype(np.float32))

    def score(self, rgb: FloatArray) -> Scores:
        """Average the highest scoring fraction of the smoothed residual map."""
        _check_image(rgb, self.config.size)
        residual = np.abs(rgb - self.mean) / self.scale
        heatmap = uniform_filter(residual.mean(axis=2), self.config.window, mode="reflect")
        k = math.ceil(heatmap.size * self.config.top_fraction)
        peak = np.partition(heatmap.ravel(), -k)[-k:]
        return Scores(float(peak.mean(dtype=np.float64)), heatmap)


class Thresholds(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    image: float = Field(ge=0)
    pixel: float = Field(ge=0)

    def decision(self, scores: Scores) -> bool:
        return scores.image > self.image

    def mask(self, scores: Scores) -> NDArray[np.bool_]:
        return scores.heatmap > self.pixel


def calibrate(config: BaselineConfig, normal_scores: list[Scores]) -> Thresholds:
    """Use empirical order statistics, with strict exceedance for both decisions."""
    if not normal_scores:
        raise ValueError("Calibration requires normal validation images")
    images = [score.image for score in normal_scores]
    pixels = np.stack([score.heatmap for score in normal_scores])
    if not np.isfinite(pixels).all() or not np.isfinite(images).all():
        raise ValueError("Non-finite calibration score")
    return Thresholds(
        image=float(np.quantile(images, config.image_quantile, method="higher")),
        pixel=float(np.quantile(pixels, config.pixel_quantile, method="higher")),
    )
