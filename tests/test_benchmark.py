import numpy as np
import pytest

from industrial_inspection.benchmark import difference, statistics
from industrial_inspection.scoring import Scores, Thresholds


def test_serial_statistics() -> None:
    result = statistics([1.0, 3.0, 2.0])
    assert result["median_ms"] == 2
    assert result["p95_ms"] == pytest.approx(2.9)
    assert result["images_s"] == 500


def test_equivalence_checks_operating_boundaries() -> None:
    a = Scores(1, np.array([[1.0, 2.0]]))
    b = Scores(1.001, np.array([[1.001, 2.0]]))
    result = difference(a, b, Thresholds(image=1, pixel=1))
    assert result["mask_changes"] == result["decision_changes"] == 1
    assert result["map_error"] == pytest.approx(0.001)
