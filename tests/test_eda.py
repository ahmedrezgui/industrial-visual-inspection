from pathlib import Path

import pytest
from PIL import Image

from industrial_inspection.eda import intensity_chart, training_profile, training_strip
from industrial_inspection.mvtec import Sample


def test_luminance_profile_and_visuals(tmp_path: Path) -> None:
    samples = []
    for value in (0, 100):
        path = tmp_path / f"{value}.png"
        Image.new("RGB", (4, 2), (value, value, value)).save(path)
        samples.append(Sample("grid", "train", "good", path))
    profile = training_profile(samples)
    assert profile.count == 2
    assert profile.pixel_mean == profile.pixel_std == 50
    assert profile.image_mean_percentiles == pytest.approx((5, 50, 95))
    assert profile.histogram[0] == profile.histogram[100] == 8
    assert sum(profile.histogram) == 16
    assert intensity_chart(profile).size == (816, 214)
    assert training_strip(samples).size == (408, 228)


@pytest.mark.parametrize(
    "samples",
    [
        [],
        [Sample("grid", "test", "good", Path("test.png"))],
        [Sample("grid", "validation", "good", Path("holdout.png"))],
        [Sample("grid", "train", "crack", Path("crack.png"))],
        [Sample(name, "train", "good", Path("train.png")) for name in ("grid", "bottle")],
    ],
)
def test_eda_rejects_invalid_selection_before_decoding(samples: list[Sample]) -> None:
    with pytest.raises(ValueError):
        training_profile(samples)
    with pytest.raises(ValueError):
        training_strip(samples)
