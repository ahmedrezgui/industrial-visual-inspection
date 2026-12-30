from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from industrial_inspection.imaging import load_sample, prepare_sample
from industrial_inspection.mvtec import Sample


@pytest.fixture
def defect(tmp_path: Path) -> Sample:
    image = tmp_path / "000.png"
    mask = tmp_path / "000_mask.png"
    pixels = np.zeros((4, 6, 3), dtype=np.uint8)
    pixels[1:3, 3:, 0] = 255
    Image.fromarray(pixels).save(image)
    Image.fromarray(pixels[:, :, 0]).save(mask)
    return Sample("bottle", "test", "crack", image, mask)


def test_alignment_and_types(defect: Sample) -> None:
    rgb, mask = load_sample(defect)
    assert rgb.shape == (4, 6, 3) and rgb.dtype == np.uint8
    assert mask.shape == (4, 6) and mask.dtype == bool
    np.testing.assert_array_equal(rgb[:, :, 0] > 0, mask)
    resized, labels = prepare_sample(defect, 12)
    assert resized.shape == (12, 12, 3) and resized.dtype == np.float32
    assert resized.min() == 0 and resized.max() == 1
    assert labels.dtype == bool
    np.testing.assert_array_equal(labels, np.repeat(np.repeat(mask, 3, axis=0), 2, axis=1))
    # Check both axes away from the corners, where bilinear blending uses four pixels.
    np.testing.assert_array_equal(resized[5, :, 0] > 0.5, labels[5, :])
    np.testing.assert_array_equal(resized[:, 9, 0] > 0.5, labels[:, 9])
    assert resized[3, 6, 0] == pytest.approx(0.5, abs=1 / 255)
    np.testing.assert_array_equal(prepare_sample(defect, 12)[0], resized)


def test_grayscale_normal_gets_three_channels_and_zero_mask(tmp_path: Path) -> None:
    path = tmp_path / "sample.png"
    Image.new("L", (7, 3), 87).save(path)
    rgb, mask = load_sample(Sample("grid", "train", "good", path))
    assert rgb.shape == (3, 7, 3) and np.all(rgb == 87)
    assert mask.shape == (3, 7) and not mask.any()


@pytest.mark.parametrize(
    ("size", "value", "message"),
    [
        ((6, 4), 128, "binary"),
        ((6, 4), 0, "Empty defect"),
        ((4, 6), 255, "dimensions"),
    ],
)
def test_bad_masks(defect: Sample, size: tuple[int, int], value: int, message: str) -> None:
    assert defect.mask
    Image.new("L", size, value).save(defect.mask)
    with pytest.raises(ValueError, match=message):
        load_sample(defect)


@pytest.mark.parametrize("target", ["image", "mask"])
def test_truncated_png(defect: Sample, target: str) -> None:
    path = getattr(defect, target)
    path.write_bytes(path.read_bytes()[:24])
    with pytest.raises(ValueError, match="Cannot read PNG"):
        load_sample(defect)


def test_invalid_size(defect: Sample) -> None:
    with pytest.raises(ValueError, match="positive"):
        prepare_sample(defect, 0)
