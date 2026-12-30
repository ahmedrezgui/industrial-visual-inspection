"""Decode paired PNGs at source resolution and prepare aligned model inputs."""

from io import BytesIO
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from industrial_inspection.mvtec import Sample


def _read_png(path: Path) -> Image.Image:
    try:
        contents = path.read_bytes()
        with Image.open(BytesIO(contents), formats=["PNG"]) as image:
            image.verify()
        # Pillow requires reopening after verification. Force a full pixel decode here.
        with Image.open(BytesIO(contents), formats=["PNG"]) as image:
            if image.is_animated:
                raise ValueError(f"Expected a single frame: {path}")
            return image.copy()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Cannot read PNG {path}: {exc}") from exc


def read_rgb(path: Path) -> NDArray[np.uint8]:
    image = _read_png(path)
    if image.mode not in {"RGB", "L"}:
        raise ValueError(f"Unsupported image mode {image.mode}: {path}")
    return np.asarray(image.convert("RGB"))


def load_sample(sample: Sample) -> tuple[NDArray[np.uint8], NDArray[np.bool_]]:
    """Return RGB uint8 (H, W, 3) and a boolean (H, W) mask at original resolution."""
    rgb = read_rgb(sample.image)
    if sample.anomalous != (sample.mask is not None):
        raise ValueError(f"Inconsistent label and mask: {sample.image}")
    if sample.mask is None:
        return rgb, np.zeros(rgb.shape[:2], dtype=bool)

    annotation = _read_png(sample.mask)
    if annotation.size != (rgb.shape[1], rgb.shape[0]):
        raise ValueError(f"Mask dimensions differ from {sample.image}: {sample.mask}")
    if annotation.mode not in {"1", "L"}:
        raise ValueError(f"Expected a grayscale mask: {sample.mask}")
    values = np.asarray(annotation.convert("L"))
    if not np.all((values == 0) | (values == 255)):
        raise ValueError(f"Expected binary mask values 0 and 255: {sample.mask}")
    mask = values > 0
    if not mask.any():
        raise ValueError(f"Empty defect mask: {sample.mask}")
    return rgb, mask


def prepare_sample(sample: Sample, size: int) -> tuple[NDArray[np.float32], NDArray[np.bool_]]:
    """Resize to a square and scale RGB to [0, 1]. Never interpolate mask labels."""
    return resize_pair(*load_sample(sample), size)


def resize_rgb(rgb: NDArray[np.uint8], size: int) -> NDArray[np.float32]:
    if size <= 0:
        raise ValueError("Image size must be positive")
    resized = Image.fromarray(rgb).resize((size, size), Image.Resampling.BILINEAR)
    return np.asarray(resized, dtype=np.float32) / 255


def resize_pair(
    rgb: NDArray[np.uint8], mask: NDArray[np.bool_], size: int
) -> tuple[NDArray[np.float32], NDArray[np.bool_]]:
    """Apply the same geometry to a decoded image and its annotation."""
    if rgb.shape[:2] != mask.shape:
        raise ValueError("Image and mask dimensions differ")
    resized = resize_rgb(rgb, size)
    labels = Image.fromarray(mask).resize((size, size), Image.Resampling.NEAREST)
    return resized, np.asarray(labels)
