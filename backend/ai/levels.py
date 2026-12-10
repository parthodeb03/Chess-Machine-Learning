"""Factory pattern for the ten progressive AI configurations."""
from __future__ import annotations

from backend.patterns.strategy import LevelConfig

LEVEL_CONFIGS: dict[int, LevelConfig] = {
    1: LevelConfig(1, "First Steps", "ml_policy", "Decision Tree policy", 0, False, True, 0.3, 0.65, 0.3, 1_000, description="Learns likely moves from the dataset and deliberately plays imperfectly."),
    2: LevelConfig(2, "Opening Principles", "shallow_search", "Logistic Regression + 1-ply search", 1, False, True, 0.5, 0.45, 0.5, 3_000, description="Ranks candidate moves with a probabilistic policy and shallow search."),
    3: LevelConfig(3, "The Ensemble", "search", "Random Forest + alpha-beta", 2, False, True, 0.7, 0.32, 0.8, 8_000, description="Ensemble move prediction with two-ply tactical checking."),
    # L4 intentionally runs policy-free: measured head-to-head play showed the
    # top-50 Gradient Boosting prior (2.8x move weight) steers depth-2 search into
    # losing lines. Its edge over L3 is deeper search (depth 3) plus quiescence.
    # See experiments/LEVEL_BENCHMARK.md.
    4: LevelConfig(4, "Rising Pressure", "search", "Alpha-beta + quiescence", 3, True, False, 0.8, 0.22, 1.0, 12_000, description="Three-ply quiescence search with safer tactical lines and less randomness than Level 3."),
    5: LevelConfig(5, "Pattern Recognition", "search", "MLP policy + alpha-beta", 3, True, True, 0.9, 0.15, 1.2, 20_000, description="Neural baseline policy combined with three-ply search."),
    6: LevelConfig(6, "Tactical Awareness", "search", "MLP + position evaluation", 3, True, True, 0.9, 0.10, 1.4, 25_000, description="Tactical and positional search with quiescence."),
    7: LevelConfig(7, "The Strategist", "search", "PyTorch policy + minimax/alpha-beta", 3, True, True, 1.2, 0.06, 1.6, 35_000, description="Neural policy-guided minimax with stronger move ordering."),
    8: LevelConfig(8, "Deep Calculation", "search", "PyTorch policy + deep search + quiescence", 4, True, True, 1.3, 0.03, 2.0, 45_000, description="Deeper search and quiescence for difficult tactical positions."),
    9: LevelConfig(9, "The Profiler", "adaptive_search", "Statistical player model + adaptive search", 4, True, True, 1.4, 0.0, 2.4, 55_000, adaptive=True, description="Uses measured player weaknesses to choose provocative lines."),
    10: LevelConfig(10, "Grandmaster", "stockfish", "Stockfish UCI (deep alpha-beta fallback)", 5, True, False, 0.0, 0.0, 2.8, 70_000, use_stockfish=True, description="Full-strength UCI analysis; falls back to deep alpha-beta if Stockfish is absent."),
}


class LevelFactory:
    """Creates immutable level configurations from a single registry."""

    @staticmethod
    def get(level: int) -> LevelConfig:
        if level not in LEVEL_CONFIGS:
            raise ValueError("Level must be between 1 and 10")
        return LEVEL_CONFIGS[level]

    @staticmethod
    def all() -> list[LevelConfig]:
        return [LEVEL_CONFIGS[i] for i in range(1, 11)]
