from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")


def test_frozen_features_are_repeatable_and_spatial() -> None:
    from torchvision.models import resnet18

    from industrial_inspection.features import ResNet18Patches

    torch.manual_seed(0)
    extractor = ResNet18Patches(resnet18(weights=None))
    frame = np.random.default_rng(42).random((64, 64, 3), dtype=np.float32)
    features = extractor(frame)
    assert features.shape == (8, 8, 384)
    assert features.dtype == np.float32
    assert not extractor.fine.training and not extractor.coarse.training
    assert not any(p.requires_grad for p in extractor.fine.parameters())
    np.testing.assert_array_equal(features, extractor(frame))
    np.testing.assert_allclose(features, extractor.channels_last()(frame), atol=2e-6)
    for level in (features[..., :128], features[..., 128:]):
        np.testing.assert_allclose(np.linalg.norm(level, axis=2), 1, atol=1e-5)


def test_unknown_weights_are_rejected_before_loading(tmp_path: Path) -> None:
    from industrial_inspection.features import ResNet18Patches

    weights = tmp_path / "weights.pth"
    weights.write_bytes(b"unexpected file")
    with pytest.raises(ValueError, match="IMAGENET1K_V1"):
        ResNet18Patches.load(weights)
