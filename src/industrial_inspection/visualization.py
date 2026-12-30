"""Offline, fixed-scale localization review panels."""

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw, ImageFont

from industrial_inspection.scoring import FloatArray, Scores, Thresholds

# Dark blue through cyan to orange and yellow.
_PALETTE = np.array([[8, 20, 43], [27, 74, 147], [37, 198, 208], [249, 93, 44], [255, 235, 115]])


def _colorize(values: FloatArray, limit: float) -> Image.Image:
    levels = np.linspace(0, limit, len(_PALETTE))
    channels = [np.interp(values, levels, channel) for channel in _PALETTE.T]
    return Image.fromarray(np.stack(channels, axis=-1).astype(np.uint8))


def localization(
    rgb: FloatArray, scores: Scores, thresholds: Thresholds
) -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    original = Image.fromarray(np.rint(rgb * 255).astype(np.uint8))
    prediction = Image.fromarray(thresholds.mask(scores)).convert("L")
    limit = 2 * thresholds.pixel if thresholds.pixel > 0 else 1.0
    heat = _colorize(scores.heatmap, limit)
    overlay = Image.composite(Image.blend(original, heat, 0.65), original, prediction)
    return original, heat, prediction, overlay


def comparison(
    rgb: FloatArray,
    scores: Scores,
    thresholds: Thresholds,
    category: str,
    truth: NDArray[np.bool_] | None = None,
) -> Image.Image:
    """Show model-resolution evidence, with no implied annotation on unlabeled inputs."""
    original, heat, prediction, overlay = localization(rgb, scores, thresholds)
    limit = 2 * thresholds.pixel if thresholds.pixel > 0 else 1.0
    panels = [("Input", original)]
    if truth is not None:
        panels.append(("Ground truth", Image.fromarray(truth)))
    panels.extend([("Anomaly map", heat), ("Predicted mask", prediction), ("Overlay", overlay)])

    side = 256
    canvas = Image.new("RGB", ((side + 12) * len(panels) + 28, 396), "#0e1b30")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=16)
    decision = "ALARM" if thresholds.decision(scores) else "NORMAL"
    color = "#ffaf79" if decision == "ALARM" else "#78e7cb"
    draw.text((20, 15), f"{category.upper()}   /   {decision}", fill=color, font=font)
    caption = f"Image score  {scores.image:.4f}     /     threshold  {thresholds.image:.4f}"
    draw.text((canvas.width - 20, 15), caption, fill="white", font=font, anchor="ra")
    for index, (title, panel) in enumerate(panels):
        x = 20 + index * (side + 12)
        draw.text((x, 54), title, fill="#bfcee4", font=font)
        canvas.paste(panel.resize((side, side), Image.Resampling.NEAREST), (x, 79))

    ramp = np.linspace(0, limit, 196, dtype=np.float32)[None, :]
    canvas.paste(_colorize(ramp, limit).resize((196, 12)), (42, 358))
    draw.text((20, 355), "0", font=font)
    draw.text((250, 355), f"{limit:.4f}+", font=font)
    draw.text((380, 355), f"Pixel threshold  {thresholds.pixel:.4f}", font=font)
    draw.text(
        (canvas.width - 20, 355),
        "Overlay shows flagged pixels only",
        font=font,
        fill="#bfcee4",
        anchor="ra",
    )
    return canvas
