"""Binary image or pixel metrics with anomaly as the positive class."""

import numpy as np
from numpy.typing import NDArray
from sklearn.metrics import average_precision_score, roc_auc_score


def binary_metrics(
    labels: NDArray[np.bool_], scores: NDArray[np.floating], predicted: NDArray[np.bool_]
) -> dict[str, int | float]:
    """Pool all entries. Undefined precision (no alarms) is recorded as zero."""
    if labels.shape != scores.shape or predicted.shape != labels.shape:
        raise ValueError("Metric inputs must have matching shapes")
    if labels.dtype != bool or predicted.dtype != bool:
        raise ValueError("Expected boolean labels and decisions")
    if not np.isfinite(scores).all():
        raise ValueError("Expected finite scores")

    truth = labels.ravel()
    values = scores.ravel()
    decisions = predicted.ravel()
    positives = int(np.count_nonzero(truth))
    if positives == 0 or positives == truth.size:
        raise ValueError("Ranking metrics require both positive and negative examples")
    tp = int(np.count_nonzero(truth & decisions))
    fp = int(np.count_nonzero(decisions)) - tp
    fn = positives - tp
    tn = truth.size - positives - fp
    return {
        "auroc": float(roc_auc_score(truth, values)),
        "ap": float(average_precision_score(truth, values)),
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / positives,
        "f1": 2 * tp / (2 * tp + fp + fn),
        "iou": tp / (tp + fp + fn),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
    }
