"""Pair frozen test reports and summarize changes without exporting sample paths."""

import argparse
import json
from pathlib import Path


def compare(baseline: dict, advanced: dict) -> dict:
    if baseline["split"] != "test" or advanced["split"] != "test":
        raise ValueError("Expected final test reports")
    left, right = baseline["categories"], advanced["categories"]
    if not left or left.keys() != right.keys():
        raise ValueError("Different category sets")
    changes = {}
    for category, old in left.items():
        new = right[category]
        a, b = old["model"], new["model"]
        if (a["method"], b["method"]) != ("spatial-rgb-v1", "patchcore-r18-v1"):
            raise ValueError("Expected spatial RGB followed by PatchCore")
        if any(
            a[k] != b[k] for k in ("manifest_sha256", "dataset", "train_count", "validation_count")
        ) or any(
            a["config"][k] != b["config"][k]
            for k in ("size", "image_quantile", "pixel_quantile", "top_fraction")
        ):
            raise ValueError("Incompatible dataset, resolution or calibration policy")

        def paired(report: dict) -> dict:
            labels = {
                (row["image"], row["defect"], row["anomalous"], row["defect_pixels"]): row[
                    "outcome"
                ]
                for row in report["samples"]
            }
            if not labels or len(labels) != len(report["samples"]):
                raise ValueError("Missing or duplicate samples")
            return labels

        before, after = paired(old), paired(new)
        if before.keys() != after.keys():
            raise ValueError("Unpaired observations")
        changes[category] = {
            "recovered": sum(v == "fn" and after[k] == "tp" for k, v in before.items()),
            "new_misses": sum(v == "tp" and after[k] == "fn" for k, v in before.items()),
            "new_false_alarms": sum(v == "tn" and after[k] == "fp" for k, v in before.items()),
            "resolved_false_alarms": sum(v == "fp" and after[k] == "tn" for k, v in before.items()),
            "delta": {
                level: {
                    key: new[level][key] - old[level][key]
                    for key in ("auroc", "ap", "recall", "f1")
                }
                for level in ("image", "pixel")
            },
        }
    return changes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("advanced", type=Path)
    args = parser.parse_args()
    try:
        baseline = json.loads(args.baseline.read_bytes())
        advanced = json.loads(args.advanced.read_bytes())
        print(json.dumps(compare(baseline, advanced), indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
