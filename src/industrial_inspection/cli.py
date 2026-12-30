"""Run an anomaly detector offline."""

import argparse
import os
from pathlib import Path

from industrial_inspection.experiment import AuditedDataset
from industrial_inspection.fitting import Model, fit_all
from industrial_inspection.patchcore import load_extractor
from industrial_inspection.prediction import predict_file


def main(argv: list[str] | None = None) -> None:
    _run(argv, False)


def patch_main(argv: list[str] | None = None) -> None:
    _run(argv, True)


def _run(argv: list[str] | None, advanced: bool) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    train = commands.add_parser("fit", help="Fit on training images and calibrate on validation")
    test = commands.add_parser("evaluate", help="Score the test split with frozen artifacts")
    for command in (train, test):
        command.add_argument("--root", type=Path, default=os.getenv("MVTEC_ROOT", "data/mvtec_ad"))
        command.add_argument(
            "--manifest", type=Path, default=Path("reports/generated/manifest.json")
        )
    test.add_argument("--models", type=Path, required=True)
    test.add_argument("--output", type=Path, required=True, help="New report directory")
    train.add_argument(
        "--config",
        type=Path,
        default=Path("configs/patchcore.toml" if advanced else "configs/baseline.toml"),
    )
    train.add_argument("--output", type=Path, required=True, help="New model directory")
    predict = commands.add_parser("predict", help="Score one or more unlabeled PNGs")
    predict.add_argument("--model", type=Path, required=True)
    predict.add_argument("--image", type=Path, nargs="+", required=True)
    predict.add_argument("--output", type=Path, required=True, help="New prediction directory")
    if advanced:
        for command in (train, test, predict):
            command.add_argument(
                "--weights",
                type=Path,
                default=os.getenv("PATCHCORE_WEIGHTS", "artifacts/resnet18-f37072fd.pth"),
            )
    args = parser.parse_args(argv)
    try:
        extract = load_extractor(args.weights) if advanced else None
        if args.command == "predict":
            model = Model.load(args.model, extract)
            if len(args.image) == 1:
                predict_file(model, args.image[0], args.output)
            else:
                args.output.mkdir(parents=True, exist_ok=False)
                for index, path in enumerate(args.image, 1):
                    predict_file(model, path, args.output / f"{index:04d}")
        elif args.command == "evaluate":
            from industrial_inspection.evaluation import evaluate

            evaluate(AuditedDataset(args.root, args.manifest), args.models, args.output, extract)
        else:
            fit_all(AuditedDataset(args.root, args.manifest), args.config, args.output, extract)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
