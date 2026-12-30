"""Guard the public comparisons against accidental artifact or dataset drift."""

import json
from pathlib import Path

import pytest

RESULTS = Path(__file__).resolve().parents[1] / "docs" / "results"


def test_benchmarks_measure_the_evaluated_artifacts() -> None:
    runs = json.loads((RESULTS / "cpu-v1.json").read_bytes())
    for method, key in [("spatial-rgb-v1", "rgb"), ("patchcore-r18-v1", "patch")]:
        report = json.loads((RESULTS / f"{method}.json").read_bytes())
        assert report["split"] == "test"
        assert {r["category"] for r in runs} == report["categories"].keys()
        for run in runs:
            result = report["categories"][run["category"]]
            assert "samples" not in result
            model = result["model"]
            assert run["manifest_sha256"] == model["manifest_sha256"]
            assert run["validation_images"] == model["validation_count"]
            assert run["size"] == model["config"]["size"]
            assert run["artifacts"][key]["sha256"] == result["artifact_sha256"]
            if key == "patch":
                assert model["weights_sha256"] == run["artifacts"]["weights"]["sha256"]
            totals = []
            for level in ("image", "pixel"):
                metrics = result[level]
                tp, fp, fn, tn = (metrics[k] for k in ("tp", "fp", "fn", "tn"))
                totals.append(tp + fp + fn + tn)
                assert metrics["precision"] == pytest.approx(tp / (tp + fp))
                assert metrics["recall"] == pytest.approx(tp / (tp + fn))
                assert metrics["iou"] == pytest.approx(tp / (tp + fp + fn))
            assert totals[1] == totals[0] * run["size"] ** 2
