"""Run the statistical baseline offline."""

import argparse
import os
from pathlib import Path

from industrial_inspection.experiment import AuditedDataset
from industrial_inspection.fitting import fit_all


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    train = commands.add_parser("fit", help="Fit on training images and calibrate on validation")
    train.add_argument("--root", type=Path, default=os.getenv("MVTEC_ROOT", "data/mvtec_ad"))
    train.add_argument("--manifest", type=Path, default=Path("reports/generated/manifest.json"))
    train.add_argument("--config", type=Path, default=Path("configs/baseline.toml"))
    train.add_argument("--output", type=Path, required=True, help="New model directory")
    args = parser.parse_args(argv)
    try:
        fit_all(AuditedDataset(args.root, args.manifest), args.config, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
