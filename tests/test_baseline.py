import tomllib
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from industrial_inspection.baseline import BaselineConfig, Reference
from industrial_inspection.scoring import Scores, calibrate


def config(**changes: object) -> BaselineConfig:
    values = tomllib.loads((Path(__file__).parents[1] / "configs/baseline.toml").read_text())
    return BaselineConfig.model_validate({**values, **changes})


def test_fit_and_localize_tiny_patch() -> None:
    cfg = config(size=8, window=1, top_fraction=4 / 64)
    a = np.full((8, 8, 3), 0.25, dtype=np.float32)
    ref = Reference.fit(cfg, iter([a, 3 * a]))
    np.testing.assert_allclose(ref.mean, 0.5)
    np.testing.assert_allclose(ref.scale, 0.25)
    changed = ref.mean.copy()
    changed[1:3, 4:6] = 1
    scores = ref.score(changed)
    assert scores.image == pytest.approx(2)
    assert scores.heatmap.shape == (8, 8)
    np.testing.assert_array_equal(scores.heatmap > 0, changed[:, :, 0] == 1)


def test_scale_floor_and_local_smoothing() -> None:
    cfg = config(size=9, window=3, std_floor=0.1)
    frame = np.zeros((9, 9, 3), np.float32)
    ref = Reference.fit(cfg, [frame, frame])
    assert ref.score(frame).image == 0
    frame[4, 4] = 0.9
    scores = ref.score(frame)
    np.testing.assert_allclose(scores.heatmap[3:6, 3:6], 1)
    assert scores.image == pytest.approx(1)
    assert scores.heatmap[0, 0] == 0


def test_empirical_quantiles_and_ties() -> None:
    cfg = config(size=8, window=1, image_quantile=0.6, pixel_quantile=0.75)
    scores = [Scores(i, np.full((8, 8), 2 * i, dtype=np.float32)) for i in range(5)]
    thresholds = calibrate(cfg, scores)
    assert (thresholds.image, thresholds.pixel) == (3, 6)
    assert not thresholds.decision(scores[3])
    assert not thresholds.mask(scores[3]).any()
    assert thresholds.decision(scores[4])
    assert thresholds.mask(scores[4]).all()


def test_bad_inputs() -> None:
    cfg = config()
    with pytest.raises(ValueError, match="at least two"):
        Reference.fit(cfg, [])
    with pytest.raises(ValueError, match="float32"):
        Reference.fit(cfg, [np.zeros((2, 2))])
    with pytest.raises(ValueError, match="finite"):
        Reference.fit(cfg, [np.full((256, 256, 3), np.nan, np.float32)])
    with pytest.raises(ValueError, match="validation"):
        calibrate(cfg, [])


@pytest.mark.parametrize(
    "bad",
    [
        {"window": 4},
        {"window": 257},
        {"std_floor": 0},
        {"size": -1},
        {"top_fraction": 0},
        {"pixel_quantile": 1},
        {"image_quantile": -0.1},
    ],
)
def test_config_validation(bad: dict) -> None:
    with pytest.raises(ValidationError):
        config(**bad)
