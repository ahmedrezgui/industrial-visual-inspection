"""Scoring and calibration shared by anomaly detectors."""

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field

FloatArray = NDArray[np.float32]


class ScoringConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)

    size: int = Field(ge=8, le=1024)
    top_fraction: float = Field(gt=0, le=1)
    image_quantile: float = Field(gt=0, lt=1)
    pixel_quantile: float = Field(gt=0, lt=1)


@dataclass(frozen=True)
class Scores:
    image: float
    heatmap: FloatArray


def check_image(rgb: FloatArray, size: int) -> None:
    if rgb.shape != (size, size, 3) or rgb.dtype != np.float32:
        raise ValueError(f"Expected float32 RGB with shape ({size}, {size}, 3)")
    if not (rgb.min() >= 0 and rgb.max() <= 1):
        raise ValueError("Expected finite values in [0, 1]")


def aggregate(heatmap: FloatArray, config: ScoringConfig) -> Scores:
    """Average the strongest fraction of a finite, model-resolution anomaly map."""
    if heatmap.shape != (config.size, config.size) or not np.isfinite(heatmap).all():
        raise ValueError("Invalid anomaly map")
    k = math.ceil(heatmap.size * config.top_fraction)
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


def calibrate(config: ScoringConfig, normal_scores: list[Scores]) -> Thresholds:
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
