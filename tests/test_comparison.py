import json
from copy import deepcopy
from pathlib import Path

import pytest

from industrial_inspection.comparison import compare


def test_pairing():
    left = json.loads(Path("docs/results/spatial-rgb-v1.json").read_bytes())
    for group in left["categories"].values():
        group["samples"] = [
            dict(image="one", defect="fault", anomalous=True, defect_pixels=2, outcome="fn")
        ]
    right = deepcopy(left)
    for group in right["categories"].values():
        group["model"]["method"] = "patchcore-r18-v1"
        group["samples"][0]["outcome"] = "tp"
    assert compare(left, right)["grid"]["recovered"] == 1
    grid = right["categories"]["grid"]
    grid["samples"][0]["image"] = "different"
    with pytest.raises(ValueError, match="Unpaired"):
        compare(left, right)
    grid["model"]["config"]["size"] = 64
    with pytest.raises(ValueError, match="Incompatible"):
        compare(left, right)
