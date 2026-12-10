"""Loads trained move-policy models and exposes legal-move probabilities."""
from __future__ import annotations

import json
from pathlib import Path
from threading import Lock

import chess
import joblib
import numpy as np

from backend.core.config import settings
from backend.machine_learning.features import board_to_features


class PolicyService:
    """Cache models in memory; expose a graceful empty result when absent."""

    LEVEL_MODELS = {
        1: "decision_tree.joblib",
        2: "logistic_regression.joblib",
        3: "random_forest.joblib",
        4: "gradient_boosting.joblib",
        5: "mlp.joblib",
        6: "mlp.joblib",
        7: "pytorch_policy.pt",
        8: "pytorch_policy.pt",
    }

    def __init__(self) -> None:
        self._cache: dict[str, object] = {}
        self._lock = Lock()
        self.model_dir = Path(settings.model_dir)
        self.metadata_path = self.model_dir / "metadata.json"

    def available_models(self) -> dict[str, bool]:
        return {name: (self.model_dir / name).exists() for name in set(self.LEVEL_MODELS.values())}

    def metadata(self) -> dict:
        if not self.metadata_path.exists():
            return {}
        try:
            return json.loads(self.metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def load(self, filename: str):
        with self._lock:
            if filename in self._cache:
                return self._cache[filename]
            path = self.model_dir / filename
            if not path.exists():
                return None
            try:
                if path.suffix == ".pt":
                    from backend.machine_learning.torch_policy import (
                        OUTPUT_CLASSES, load_torch_policy,
                    )
                    model = load_torch_policy(path)
                    classes = np.arange(OUTPUT_CLASSES)
                else:
                    model = joblib.load(path)
                    classes = getattr(model, "classes_", np.array([], dtype=int))
            except Exception:
                return None
            self._cache[filename] = (model, classes)
            return self._cache[filename]

    def predict(self, board: chess.Board, level: int) -> dict[str, float]:
        filename = self.LEVEL_MODELS.get(level)
        if not filename:
            return {}
        loaded = self.load(filename)
        if loaded is None:
            return {}
        model, classes = loaded
        features = board_to_features(board).reshape(1, -1)
        try:
            probabilities = model.predict_proba(features)[0]
        except Exception:
            return {}
        legal = {move.uci() for move in board.legal_moves}
        result: dict[str, float] = {}
        for class_id, probability in zip(classes, probabilities):
            from_square, to_square = divmod(int(class_id), 64)
            uci = chess.square_name(from_square) + chess.square_name(to_square)
            if uci in legal:
                result[uci] = max(result.get(uci, 0.0), float(probability))
        return result

    def policy_for_move(self, board: chess.Board, move: chess.Move, level: int) -> float:
        return self.predict(board, level).get(move.uci(), 0.0)

    def warm_up(self) -> None:
        """Load policy artifacts in the background after startup.

        This is model loading, not training. It avoids paying a cold disk-load
        penalty on the player's first move at a level that uses a large model.
        """
        import time

        for filename in sorted(set(self.LEVEL_MODELS.values())):
            started = time.perf_counter()
            loaded = self.load(filename)
            status = "loaded" if loaded else "missing"
            print(
                f"policy warm-up: {filename} {status} "
                f"in {time.perf_counter() - started:.2f}s",
                flush=True,
            )


policy_service = PolicyService()
