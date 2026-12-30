"""Generate an original synthetic flange fixture and fit a real spatial detector."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from industrial_inspection.audit import audit
from industrial_inspection.experiment import AuditedDataset
from industrial_inspection.fitting import fit_all
from industrial_inspection.mvtec import DatasetConfig


def render(seed: int, damaged: bool = False) -> tuple[Image.Image, Image.Image]:
    """Shade concentric machined surfaces with bolt holes and an optional gouge."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[-256:256, -256:256]
    radius = np.hypot(x, y)
    angle = np.arctan2(y, x)
    metal = 156 + 44 * np.sin(2 * angle) + 9 * np.sin(radius * 2.1)
    metal += rng.normal(0, 4, metal.shape)
    surface = np.where((radius < 204) & (radius > 85), metal, 24 + radius / 22)
    for edge in [85, 93, 109, 111, 187, 198, 204]:
        rim = np.abs(radius - edge) < 3
        surface[rim] = 122 + 97 * np.cos(angle[rim] + 1) * np.sign(radius[rim] - edge)
    for theta in np.arange(8) * np.pi / 4:
        dx, dy = x - 150 * np.cos(theta), y - 150 * np.sin(theta)
        d = np.hypot(dx, dy)
        surface = np.where(d < 27, 136 + 98 * np.cos(np.arctan2(dy, dx) + 1), surface)
        surface[d < 21] = 28
    mask = (np.abs(y + 52 - 0.62 * (x - 130) + 3 * np.sin(x / 6)) < 7) & (x > 90) & (x < 185)
    if damaged:
        surface[mask] = 28 + rng.normal(0, 7, mask.sum())
    rgb = surface[:, :, None] * [0.92, 1, 1.065] + rng.normal(0, 2, (*surface.shape, 1))
    return Image.fromarray(rgb.clip(0, 255).astype(np.uint8)), Image.fromarray(mask)


def create(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=False)
    images = folder / "images"
    root = images / "synthetic_flange"
    for sub in ("train/good", "test/good", "test/gouge", "ground_truth/gouge"):
        (root / sub).mkdir(parents=True)
    for seed in range(15):
        render(seed)[0].save(root / f"train/good/{seed:03}.png")
    render(70)[0].save(root / "test/good/clean.png")
    defect, mask = render(71, True)
    defect.save(root / "test/gouge/gouge.png")
    mask.save(root / "ground_truth/gouge/gouge_mask.png")
    manifest = folder / "manifest.json"
    manifest.write_text(
        json.dumps(audit(images, DatasetConfig(categories=("synthetic_flange",)))), encoding="utf8"
    )
    fit_all(AuditedDataset(images, manifest), Path("configs/baseline.toml"), folder / "models")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts/demo"))
    create(parser.parse_args().output)
