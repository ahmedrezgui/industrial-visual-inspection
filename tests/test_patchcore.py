import tomllib
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from industrial_inspection.patchcore import (
    CHANNELS,
    PatchConfig,
    PatchCore,
    coreset,
    nearest_distances,
)


def config(**updates: object) -> PatchConfig:
    values = tomllib.loads((Path(__file__).parents[1] / "configs/patchcore.toml").read_text())
    small = dict(size=32, candidates_per_image=8, bank_size=5, smoothing_sigma=0.0)
    return PatchConfig.model_validate({**values, **small, **updates})


def test_chunked_search_matches_brute_force() -> None:
    rng = np.random.default_rng(19)
    queries = rng.random((521, 12), dtype=np.float32)
    bank = rng.random((9, 12), dtype=np.float32)
    expected = np.linalg.norm(queries[:, None] - bank, axis=2).min(axis=1)
    np.testing.assert_allclose(nearest_distances(queries, bank), expected, atol=2e-6)


def test_greedy_projection_selects_distant_original_points() -> None:
    candidates = np.array([[0, 0], [0, 0], [1, 0], [100, 0]], dtype=np.float32)
    bank = coreset(candidates, 2, 1, np.random.default_rng(42))
    assert 100 in bank[:, 0] and bank[:, 0].min() <= 1
    assert np.all(bank[:, 1] == 0)
    with pytest.raises(ValueError, match="candidate count"):
        coreset(candidates, 5, 1, np.random.default_rng(42))


def test_unseen_patch_is_localized_and_known_patch_can_move() -> None:
    def extract(frame: np.ndarray) -> np.ndarray:
        grid = np.zeros((4, 4, CHANNELS), np.float32)
        grid[:, :, 0] = frame[::8, ::8, 0]
        return grid

    frame = np.zeros((32, 32, 3), dtype=np.float32)
    frame[:8, :8] = 0.2
    cfg = config(candidates_per_image=16)
    model = PatchCore.fit(cfg, [frame, frame], extract)
    repeated = PatchCore.fit(cfg, [frame, frame], extract)
    np.testing.assert_array_equal(model.bank, repeated.bank)
    shifted = np.roll(frame, 16, axis=0)
    assert model.score(shifted).image == pytest.approx(0, abs=1e-6)
    shifted[:8, -8:] = 1
    scores = model.score(shifted)
    assert scores.heatmap.shape == (32, 32)
    assert scores.image == pytest.approx(0.8)
    assert scores.heatmap[0, -1] > scores.heatmap[-1, 0]


def test_reload_bank(dataset: Path, manifest: Path, tmp_path: Path) -> None:
    from industrial_inspection.experiment import AuditedDataset
    from industrial_inspection.fitting import Model, fit

    def features(x: np.ndarray) -> np.ndarray:
        return np.repeat(x[::8, ::8, :1], CHANNELS, axis=-1)

    data = AuditedDataset(dataset, manifest)
    model = fit(data, "part", config(), features)
    path = tmp_path / "bank.npz"
    model.save(path)
    with pytest.raises(ValueError, match="extractor"):
        Model.load(path)
    restored = Model.load(path, features)
    assert restored.metadata == model.metadata
    assert restored.metadata.method == "patchcore-r18-v1"
    for _, image, _ in data.frames("part", "test", 32):
        np.testing.assert_array_equal(
            model.reference.score(image).heatmap, restored.reference.score(image).heatmap
        )


def test_invalid_grid_and_bank() -> None:
    with pytest.raises(ValidationError):
        config(candidates_per_image=17)
    with pytest.raises(ValueError, match="dimensions"):
        PatchCore(config(), np.empty((5, 4), np.float32), lambda x: x)
    with pytest.raises(ValueError, match="Non-finite"):
        PatchCore(config(), np.full((5, CHANNELS), np.nan, np.float32), lambda x: x)
    with pytest.raises(ValueError, match="patch grid"):
        PatchCore.fit(config(), [np.zeros((32, 32, 3), np.float32)], lambda x: x)
