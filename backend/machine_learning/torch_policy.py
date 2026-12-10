"""PyTorch move-policy network used by the Strategist level.

The network is a board-to-move prior. It never owns legality: inference is
restricted to the legal moves produced by python-chess.
"""
from __future__ import annotations

import torch
from torch import nn


INPUT_FEATURES = 768
OUTPUT_CLASSES = 4096


class PolicyNet(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(INPUT_FEATURES, 512),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(512, 512),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(512, OUTPUT_CLASSES),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x)


class TorchPolicyModel:
    """Small adapter exposing the same predict_proba surface as sklearn."""

    def __init__(self, model: PolicyNet) -> None:
        self.model = model.eval()

    def predict_proba(self, features):
        with torch.no_grad():
            tensor = torch.as_tensor(features, dtype=torch.float32)
            logits = self.model(tensor)
            return torch.softmax(logits, dim=1).cpu().numpy()


def load_torch_policy(path):
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if checkpoint.get("architecture") != "mlp-768-512-512-4096":
        raise ValueError("Unsupported PyTorch policy architecture")
    model = PolicyNet()
    model.load_state_dict(checkpoint["state_dict"])
    return TorchPolicyModel(model)
