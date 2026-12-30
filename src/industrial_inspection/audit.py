"""Validate the dataset and export a portable inventory without image content."""

import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from industrial_inspection.imaging import load_sample
from industrial_inspection.mvtec import DatasetConfig, Sample, index_dataset


def audit(root: Path, config: DatasetConfig) -> dict:
    """Check all source pixels and build a manifest with root-relative paths."""
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    dimensions: dict[str, tuple[int, int]] = {}
    seen: dict[str, Sample] = {}
    records = []
    for sample in index_dataset(root, config):
        rgb, mask = load_sample(sample)
        height, width = mask.shape
        if dimensions.setdefault(sample.category, (width, height)) != (width, height):
            raise ValueError(f"Inconsistent dimensions in category: {sample.image}")

        fingerprint = hashlib.sha256(rgb).hexdigest()
        previous = seen.setdefault(fingerprint, sample)
        if previous.split != sample.split:
            raise ValueError(f"Duplicate across splits: {previous.image} and {sample.image}")

        counts[sample.category][f"{sample.split}/{sample.defect}"] += 1
        records.append(
            {
                "category": sample.category,
                "split": sample.split,
                "defect": sample.defect,
                "image": sample.image.relative_to(root).as_posix(),
                "mask": sample.mask.relative_to(root).as_posix() if sample.mask else None,
                "rgb_sha256": fingerprint,
                "mask_sha256": hashlib.sha256(mask).hexdigest() if sample.mask else None,
            }
        )
    return {
        "config": config.model_dump(mode="json"),
        "width_height": dimensions,
        "counts": counts,
        "samples": records,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=os.getenv("MVTEC_ROOT", "data/mvtec_ad"))
    parser.add_argument("--config", type=Path, default=Path("configs/mvtec.toml"))
    parser.add_argument("--output", type=Path, default=Path("reports/generated/manifest.json"))
    args = parser.parse_args(argv)
    try:
        if args.output.suffix != ".json" or args.output.resolve().is_relative_to(
            args.root.resolve()
        ):
            raise ValueError("Choose a .json output outside the dataset root")
        report = audit(args.root, DatasetConfig.from_toml(args.config))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report["counts"], indent=2))
    print(f"Validated {len(report['samples'])} images. Manifest written to {args.output}")
