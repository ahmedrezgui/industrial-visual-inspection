"""Paired CPU scoring benchmark on audited normal validation frames."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from industrial_inspection.experiment import AuditedDataset, runtime
from industrial_inspection.fitting import Model
from industrial_inspection.patchcore import PatchCore, load_extractor
from industrial_inspection.scoring import Scores, Thresholds


def statistics(elapsed: list[float]) -> dict:
    return {
        "median_ms": float(np.median(elapsed)),
        "p95_ms": float(np.percentile(elapsed, 95)),
        "images_s": 1000 * len(elapsed) / sum(elapsed),
    }


def difference(a: Scores, b: Scores, thresholds: Thresholds) -> dict:
    return {
        "score_error": abs(a.image - b.image),
        "map_error": float(np.abs(a.heatmap - b.heatmap).max()),
        "mask_changes": int(np.count_nonzero(thresholds.mask(a) != thresholds.mask(b))),
        "decision_changes": int(thresholds.decision(a) != thresholds.decision(b)),
    }


def benchmark(
    data: AuditedDataset, category: str, rgb: Path, bank: Path, weights: Path, rounds: int
) -> dict:
    import psutil

    from industrial_inspection.features import ResNet18Patches

    features = load_extractor(weights)
    baseline = Model.load(rgb)
    model = Model.load(bank, features)
    if not isinstance(model.reference, PatchCore) or not isinstance(features, ResNet18Patches):
        raise ValueError("Expected a ResNet-18 memory bank")
    config = model.metadata.config
    for meta in [model.metadata, baseline.metadata]:
        if (
            meta.category != category
            or meta.manifest_sha256 != data.digest
            or meta.config.size != config.size
        ):
            raise ValueError("Category, manifest and image size must match")
    optimized = PatchCore(config, model.reference.bank, features.channels_last())
    detectors = {"rgb": baseline.reference, "patch": model.reference, "channels_last": optimized}
    timings = {name: [] for name in detectors}
    frames = [image for _, image, _ in data.frames(category, "validation", config.size)]
    for detector in detectors.values():
        for _ in range(5):
            detector.score(frames[0])
    errors = []
    process = psutil.Process()
    rss = process.memory_info().rss
    for i in range(rounds):
        for j, frame in enumerate(frames):
            order = list(detectors)
            shift = (i + j) % len(order)
            outputs = {}
            for name in order[shift:] + order[:shift]:
                detector = detectors[name]
                start = perf_counter_ns()
                scores = detector.score(frame)
                timings[name].append((perf_counter_ns() - start) / 1e6)
                outputs[name] = scores
            rss = max(rss, process.memory_info().rss)
            if i == 0:
                errors.append(
                    difference(
                        outputs["patch"], outputs["channels_last"], model.metadata.thresholds
                    )
                )
    return {
        "category": category,
        "manifest_sha256": data.digest,
        "runtime": runtime(),
        "validation_images": len(frames),
        "rounds": rounds,
        "warmup": 5,
        "size": config.size,
        "combined_sampled_rss_bytes": rss,
        "artifacts": {
            name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for name, p in (("rgb", rgb), ("patch", bank), ("weights", weights))
        },
        "score_only": {k: statistics(v) for k, v in timings.items()},
        "equivalence": {
            key: (max if key.endswith("error") else sum)(row[key] for row in errors)
            for key in errors[0]
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=os.getenv("MVTEC_ROOT", "data/mvtec_ad"))
    parser.add_argument("--manifest", type=Path, default=Path("reports/generated/manifest.json"))
    parser.add_argument(
        "--weights",
        type=Path,
        default=os.getenv("PATCHCORE_WEIGHTS", "artifacts/resnet18-f37072fd.pth"),
    )
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--patch", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.rounds < 1 or args.output.exists():
        parser.error("Use at least one round and a new output file")
    data = AuditedDataset(args.root, args.manifest)
    report = [
        benchmark(
            data, c, args.baseline / f"{c}.npz", args.patch / f"{c}.npz", args.weights, args.rounds
        )
        for c in data.config.categories
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf8", newline="\n") as target:
        json.dump(report, target, indent=2, allow_nan=False)
        target.write("\n")
