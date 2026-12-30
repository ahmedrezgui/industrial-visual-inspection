"""Frozen multiscale patch descriptors for the CPU PatchCore variant."""

import hashlib
from io import BytesIO
from pathlib import Path

import numpy as np
import torch
from numpy.typing import NDArray
from torch import nn
from torch.nn import functional as F
from torchvision.models import resnet18
from torchvision.models.resnet import ResNet

WEIGHTS_SHA256 = "f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec"
CHANNELS = 128 + 256


class ResNet18Patches:
    """Use layer2 and layer3 at stride 8 without a classification crop."""

    def __init__(self, backbone: ResNet):
        self.fine = (
            nn.Sequential(
                backbone.conv1,
                backbone.bn1,
                backbone.relu,
                backbone.maxpool,
                backbone.layer1,
                backbone.layer2,
            )
            .eval()
            .requires_grad_(False)
        )
        self.coarse = backbone.layer3.eval().requires_grad_(False)
        self.mean = torch.tensor([0.485, 0.456, 0.406])[:, None, None]
        self.std = torch.tensor([0.229, 0.224, 0.225])[:, None, None]

    @classmethod
    def load(cls, path: Path) -> "ResNet18Patches":
        """Only accept the pinned torchvision ImageNet-1K V1 checkpoint."""
        contents = path.read_bytes()
        if hashlib.sha256(contents).hexdigest() != WEIGHTS_SHA256:
            raise ValueError("Expected torchvision ResNet-18 IMAGENET1K_V1 weights")
        net = resnet18(weights=None)
        net.load_state_dict(torch.load(BytesIO(contents), map_location="cpu", weights_only=True))
        return cls(net)

    @torch.inference_mode()
    def __call__(self, rgb: NDArray[np.float32]) -> NDArray[np.float32]:
        source = torch.from_numpy(rgb).permute(2, 0, 1)
        fine = self.fine(((source - self.mean) / self.std).unsqueeze(0))
        coarse = self.coarse(fine)
        # Aggregate local neighborhoods before aligning the two feature grids.
        fine = F.avg_pool2d(fine, 3, stride=1, padding=1)
        coarse = F.avg_pool2d(coarse, 3, stride=1, padding=1)
        coarse = F.interpolate(coarse, size=fine.shape[-2:], mode="bilinear", align_corners=False)
        features = torch.cat([F.normalize(fine, dim=1), F.normalize(coarse, dim=1)], dim=1)
        return features[0].permute(1, 2, 0).contiguous().numpy()
