"""AI context that combines level strategy, ML policy, and search."""
from __future__ import annotations

import random
import time
from dataclasses import dataclass

import chess

from backend.ai.levels import LevelFactory
from backend.chess_engine.evaluation import PIECE_VALUES
from backend.chess_engine.search import SearchEngine
from backend.machine_learning.policy import policy_service
from backend.patterns.adapter import stockfish
from backend.patterns.strategy import LevelConfig, MoveStrategy


@dataclass
class AIResult:
    move: chess.Move
    source: str
    thinking_ms: int
    policy_used: bool
    search_depth: int


class AIPlayer(MoveStrategy):
    def choose_move(
        self,
        board: chess.Board,
        config: LevelConfig,
        policy: dict[str, float],
        profile: dict,
    ) -> chess.Move:
        return self.choose(board, config.level, profile).move

    def choose(
        self,
        board: chess.Board,
        level: int,
        profile: dict | None = None,
        config: LevelConfig | None = None,
    ) -> AIResult:
        started = time.monotonic()
        config = config or LevelFactory.get(level)
        profile = profile or {}
        legal = list(board.legal_moves)
        if not legal:
            raise ValueError("No legal moves available")
        policy = policy_service.predict(board, level) if config.use_policy else {}

        if config.use_stockfish and stockfish.available:
            move = stockfish.choose_move(
                board,
                depth=config.depth + 8,
                time_limit=max(0.25, config.time_limit),
            )
            if move is not None:
                return AIResult(
                    move=move,
                    source="stockfish",
                    thinking_ms=int((time.monotonic() - started) * 1000),
                    policy_used=False,
                    search_depth=config.depth + 8,
                )

        if config.depth <= 0:
            move = self._policy_choice(board, policy, config.randomness)
            return AIResult(
                move=move,
                source="policy" if policy else "random",
                thinking_ms=int((time.monotonic() - started) * 1000),
                policy_used=bool(policy),
                search_depth=0,
            )

        # Key the noise stream on level+position, not just the position: two
        # search-based levels in one game must not draw identical noise.
        rng = random.Random(_seed(board, level))
        root_bias: dict[str, int] = {}
        noise = int(180 * config.randomness)
        for move in legal:
            bias = rng.randint(-noise, noise) if noise else 0
            if config.adaptive:
                bias += self._adaptive_bias(board, move, profile)
            if bias:
                root_bias[move.uci()] = bias

        engine = SearchEngine(
            time_limit=config.time_limit,
            node_limit=config.node_limit,
            quiescence=config.quiescence,
        )
        result = engine.search(board, config.depth, policy=policy, root_bias=root_bias)
        move = result.move or legal[0]
        source = "stockfish" if config.use_stockfish else ("search+policy" if policy else "search")
        if config.use_stockfish and not stockfish.available:
            source = "search (stockfish unavailable)"
        if config.adaptive:
            source += "+adaptive"
        return AIResult(
            move=move,
            source=source,
            thinking_ms=int((time.monotonic() - started) * 1000),
            policy_used=bool(policy),
            search_depth=result.depth,
        )

    def _policy_choice(
        self,
        board: chess.Board,
        policy: dict[str, float],
        randomness: float,
    ) -> chess.Move:
        legal = list(board.legal_moves)
        rng = random.Random(_seed(board, 1))
        if not policy:
            return rng.choice(legal)
        ranked = sorted(
            ((move, policy.get(move.uci(), 0.0)) for move in legal),
            key=lambda item: item[1],
            reverse=True,
        )
        # A weak level should not always play the model's first choice. Select
        # from a small candidate window with a temperature-like power.
        window = ranked[: max(2, min(5, len(ranked)))]
        weights = [max(value, 1e-6) ** 0.5 for _, value in window]
        if sum(weights) <= 0 or rng.random() < randomness / 2:
            return rng.choice(legal)
        return rng.choices([move for move, _ in window], weights=weights, k=1)[0]

    @staticmethod
    def _adaptive_bias(board: chess.Board, move: chess.Move, profile: dict) -> int:
        games = int(profile.get("games_analyzed", 0) or 0)
        if games < 3:
            return 0
        skills = profile.get("skills", {})
        defense = float(skills.get("defense", 50))
        tactics = float(skills.get("tactics", 50))
        bias = 0
        if board.gives_check(move) and defense < 60:
            bias += 30
        capture = board.piece_at(move.to_square)
        if capture is not None and tactics < 60:
            bias += int(min(PIECE_VALUES[capture.piece_type], 300) / 12)
        return bias


def _seed(board: chess.Board, level: int) -> int:
    # hashlib instead of hash(): PYTHONHASHSEED randomization would otherwise
    # make the same position play differently in every server process.
    import hashlib

    digest = hashlib.sha256(f"{board.fen()}|{board.ply()}|{level}".encode()).digest()
    return int.from_bytes(digest[:4], "little")


ai_player = AIPlayer()
