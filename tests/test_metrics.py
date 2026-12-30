import numpy as np
import pytest

from industrial_inspection.metrics import binary_metrics


def test_known_ranking_and_threshold_counts() -> None:
    labels = np.array([False, False, True, True])
    scores = np.array([0.1, 0.4, 0.35, 0.8])
    result = binary_metrics(labels, scores, scores > 0.35)
    assert result == pytest.approx(
        {
            "auroc": 0.75,
            "ap": 5 / 6,
            "precision": 0.5,
            "recall": 0.5,
            "f1": 0.5,
            "iou": 1 / 3,
            "tp": 1,
            "tn": 1,
            "fp": 1,
            "fn": 1,
        }
    )


def test_pixel_metrics_pool_normal_and_defective_frames() -> None:
    masks = np.zeros((2, 2, 2), dtype=bool)
    masks[1, 0, 0] = True
    scores = np.ones_like(masks, dtype=np.float32)
    result = binary_metrics(masks, scores, scores > 1)
    assert result["auroc"] == 0.5
    assert result["ap"] == 1 / 8
    assert result["tn"] == 7
    assert result["fn"] == 1
    assert result["precision"] == result["recall"] == result["f1"] == result["iou"] == 0


def test_invalid_inputs_are_rejected() -> None:
    labels = np.array([True, False])
    scores = np.ones(2)
    with pytest.raises(ValueError, match="matching"):
        binary_metrics(labels, scores[:, None], labels)
    with pytest.raises(ValueError, match="positive and negative"):
        binary_metrics(~np.ones_like(labels), scores, labels)
    with pytest.raises(ValueError, match="finite"):
        binary_metrics(labels, np.array([1.0, np.nan]), labels)
    with pytest.raises(ValueError, match="boolean"):
        binary_metrics(labels, scores, scores)
