"""Strategy pattern interface.

The level factory supplies concrete configurations; AIPlayer is the context
that invokes the configured strategy.  Search and ML policy remain separate
collaborators.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import chess


@dataclass(frozen=True)
class LevelConfig:
    level: int
    name: str
    strategy: str
    algorithm: str
    depth: int
    quiescence: bool
    use_policy: bool
    policy_weight: float
    randomness: float
    time_limit: float
    node_limit: int
    use_stockfish: bool = False
    adaptive: bool = False
    description: str = ""


class MoveStrategy(ABC):
    @abstractmethod
    def choose_move(
        self,
        board: chess.Board,
        config: LevelConfig,
        policy: dict[str, float],
        profile: dict,
    ) -> chess.Move:
        raise NotImplementedError
