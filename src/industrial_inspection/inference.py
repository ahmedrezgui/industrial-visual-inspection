"""Local, stateless image inference for trusted model archives."""

import base64
import hashlib
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from pydantic import BaseModel

from industrial_inspection.fitting import Model
from industrial_inspection.imaging import resize_rgb
from industrial_inspection.prediction import decision_record
from industrial_inspection.scoring import Thresholds
from industrial_inspection.visualization import localization

MAX_BYTES = 10 * 1024**2
FORMATS = {"image/png": "PNG", "image/jpeg": "JPEG"}


class ModelInfo(BaseModel):
    id: str
    method: str
    category: str
    size: int
    thresholds: Thresholds
    artifact_sha256: str


class Prediction(BaseModel):
    category: str
    method: str
    artifact_sha256: str
    score: float
    anomalous: bool
    thresholds: Thresholds
    flagged_pixels: int
    heatmap: str
    mask: str
    overlay: str


def decode(data: bytes, media_type: str) -> np.ndarray:
    try:
        with Image.open(BytesIO(data), formats=[FORMATS[media_type]]) as image:
            if image.width * image.height > 12_000_000 or getattr(image, "n_frames", 1) != 1:
                raise ValueError("Expected a single frame up to 12 MP")
            if image.mode not in {"RGB", "L", "RGBA", "P"}:
                raise ValueError("Unsupported color format")
            oriented = ImageOps.exif_transpose(image)
            if image.mode in {"RGBA", "P"} or "transparency" in image.info:
                rgba = oriented.convert("RGBA")
                if rgba.getchannel("A").getextrema() != (255, 255):
                    raise ValueError("Transparent image")
            return np.asarray(oriented.convert("RGB"))
    except (OSError, Image.DecompressionBombError, SyntaxError, ValueError, OverflowError) as exc:
        raise ValueError("Choose a valid, opaque, single-frame PNG or JPEG up to 12 MP.") from exc


def png(image: Image.Image) -> str:
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


class Detector:
    def __init__(self, model: Model, digest: str):
        self.model = model
        meta = model.metadata
        self.info = ModelInfo(
            id=f"{meta.category}/{meta.method}",
            method=meta.method,
            category=meta.category,
            thresholds=meta.thresholds,
            size=meta.config.size,
            artifact_sha256=digest,
        )

    def predict(self, rgb: np.ndarray) -> Prediction:
        frame = resize_rgb(rgb, self.info.size)
        scores = self.model.reference.score(frame)
        _, heat, mask, overlay = localization(frame, scores, self.info.thresholds)
        return Prediction(
            **decision_record(self.model, scores),
            artifact_sha256=self.info.artifact_sha256,
            heatmap=png(heat),
            mask=png(mask),
            overlay=png(overlay),
        )


def load_models(directory: Path | None, weights: Path | None) -> dict[str, Detector]:
    if directory is None:
        return {}
    from industrial_inspection.patchcore import load_extractor

    extract = load_extractor(weights) if weights else None
    detectors = {}
    for path in sorted(directory.rglob("*.npz")):
        model = Model.load(path, extract)
        detector = Detector(model, hashlib.sha256(path.read_bytes()).hexdigest())
        if detector.info.id in detectors:
            raise ValueError(f"Duplicate detector {detector.info.id}")
        detectors[detector.info.id] = detector
    if not detectors:
        raise ValueError("No model archives found in configured directory")
    return detectors
