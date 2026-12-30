"""Category-specific, spatially aligned RGB reference model."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Self

import numpy as np
from pydantic import Field, model_validator
from scipy.ndimage import uniform_filter

from industrial_inspection.scoring import FloatArray, Scores, ScoringConfig, aggregate, check_image


class BaselineConfig(ScoringConfig):
    std_floor: float = Field(gt=0, le=1)
    window: int = Field(ge=1)

    @model_validator(mode="after")
    def check_window(self) -> Self:
        if self.window > self.size or self.window % 2 == 0:
            raise ValueError("Use an odd smoothing window no larger than the image")
        return self


@dataclass(frozen=True)
class Reference:
    config: BaselineConfig
    mean: FloatArray
    scale: FloatArray

    def __post_init__(self) -> None:
        check_image(self.mean, self.config.size)
        check_image(self.scale, self.config.size)
        if self.scale.min() < self.config.std_floor:
            raise ValueError("Invalid reference scale")

    @classmethod
    def fit(cls, config: BaselineConfig, images: Iterable[FloatArray]) -> Self:
        """Welford updates keep memory independent of the number of training frames."""
        mean = np.zeros((config.size, config.size, 3), dtype=np.float64)
        m2 = np.zeros_like(mean)
        count = 0
        for count, rgb in enumerate(images, start=1):
            check_image(rgb, config.size)
            delta = rgb - mean
            mean += delta / count
            m2 += delta * (rgb - mean)
        if count < 2:
            raise ValueError("Fit requires at least two training images")
        scale = np.maximum(np.sqrt(m2 / count), config.std_floor)
        return cls(config, mean.astype(np.float32), scale.astype(np.float32))

    def score(self, rgb: FloatArray) -> Scores:
        """Average the highest scoring fraction of the smoothed residual map."""
        check_image(rgb, self.config.size)
        residual = np.abs(rgb - self.mean) / self.scale
        heatmap = uniform_filter(residual.mean(axis=2), self.config.window, mode="reflect")
        return aggregate(heatmap, self.config)
