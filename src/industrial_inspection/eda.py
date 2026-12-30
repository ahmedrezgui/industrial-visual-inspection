"""Training-only exploratory summaries for one category at a time."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from industrial_inspection.imaging import load_sample
from industrial_inspection.mvtec import Sample


@dataclass(frozen=True)
class TrainingProfile:
    count: int
    pixel_mean: float
    pixel_std: float
    image_mean_percentiles: tuple[float, float, float]
    histogram: tuple[int, ...]


def _check_training(samples: Sequence[Sample]) -> None:
    if not samples or len({s.category for s in samples}) != 1:
        raise ValueError("Select training images from exactly one category")
    if any(s.split != "train" or s.anomalous or s.mask is not None for s in samples):
        raise ValueError("Exploration accepts normal training images only")


def training_profile(samples: Sequence[Sample]) -> TrainingProfile:
    """Accumulate 8-bit luminance counts without stacking all images in memory."""
    _check_training(samples)
    histogram = np.zeros(256, dtype=np.int64)
    means = []
    levels = np.arange(256)
    for sample in samples:
        rgb, _ = load_sample(sample)
        counts = np.array(Image.fromarray(rgb).convert("L").histogram())
        histogram += counts
        means.append(np.average(levels, weights=counts))
    mean = np.average(levels, weights=histogram)
    variance = np.average((levels - mean) ** 2, weights=histogram)
    low, median, high = np.percentile(means, [5, 50, 95])
    return TrainingProfile(
        count=len(samples),
        pixel_mean=float(mean),
        pixel_std=float(np.sqrt(variance)),
        image_mean_percentiles=(float(low), float(median), float(high)),
        histogram=tuple(histogram.tolist()),
    )


def training_strip(samples: Sequence[Sample]) -> Image.Image:
    """Show up to four full frames spaced across the sorted training index."""
    _check_training(samples)
    count = min(4, len(samples))
    canvas = Image.new("RGB", (204 * count, 228), "#101d33")
    draw = ImageDraw.Draw(canvas)
    for column, index in enumerate(np.linspace(0, len(samples) - 1, count, dtype=int)):
        sample = samples[index]
        rgb, _ = load_sample(sample)
        frame = Image.fromarray(rgb)
        frame.thumbnail((192, 192))
        x = column * 204
        canvas.paste(frame, (x + (204 - frame.width) // 2, (204 - frame.height) // 2))
        draw.text((x + 8, 205), sample.image.name, fill="white")
    return canvas


def intensity_chart(profile: TrainingProfile) -> Image.Image:
    """Draw relative frequencies for 32 equal-width bins of 8-bit luminance."""
    bins = np.array(profile.histogram).reshape(32, 8).sum(axis=1)
    frequencies = bins / bins.sum()
    peak = frequencies.max()
    canvas = Image.new("RGB", (816, 214), "white")
    draw = ImageDraw.Draw(canvas)
    for fraction in (0, 0.5, 1):
        y = 169 - round(144 * fraction)
        draw.line((55, y, 791, y), fill="#dbe2ed")
        draw.text((4, y - 6), f"{peak * fraction:.1%}", fill="#101d33")
    for i, frequency in enumerate(frequencies):
        x = 55 + i * 23
        height = round(frequency / peak * 144)
        if height:
            draw.rectangle((x, 169 - height, x + 20, 168), fill="#2358e5")
        if i % 4 == 0:
            draw.text((x, 175), str(8 * i), fill="#101d33")
    draw.text((770, 175), "255", fill="#101d33")
    draw.text((290, 195), "Pixel intensity (8 levels per bin)", fill="#101d33")
    return canvas
