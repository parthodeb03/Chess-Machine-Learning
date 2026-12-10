"""Adapter pattern around Stockfish's UCI process.

The rest of the application only sees `StockfishAdapter`.  If no binary is
configured, `available` is false and callers use the classical search fallback.
"""
from __future__ import annotations

from pathlib import Path
from threading import Lock

import chess
import chess.engine

from backend.core.config import ROOT_DIR, settings


class StockfishAdapter:
    def __init__(self) -> None:
        configured = Path(settings.stockfish_path)
        self.path = configured if configured.is_absolute() else ROOT_DIR / configured
        self._engine: chess.engine.SimpleEngine | None = None
        self._lock = Lock()
        self._failed = False

    @property
    def available(self) -> bool:
        return self.path.exists() and not self._failed

    def _ensure_engine(self) -> chess.engine.SimpleEngine:
        if self._engine is None:
            self._engine = chess.engine.SimpleEngine.popen_uci(str(self.path))
            self._engine.configure({"Threads": 1, "Hash": 64})
        return self._engine

    def analyse(
        self,
        board: chess.Board,
        *,
        depth: int | None = None,
        time_limit: float | None = None,
    ) -> dict | None:
        if not self.available:
            return None
        with self._lock:
            try:
                engine = self._ensure_engine()
                limit = chess.engine.Limit(
                    depth=depth or settings.stockfish_depth,
                    time=time_limit or settings.stockfish_time_limit,
                )
                info = engine.analyse(
                    board,
                    limit,
                    info=chess.engine.INFO_SCORE | chess.engine.INFO_PV,
                )
                score = info.get("score")
                if score is None:
                    return None
                pov = score.pov(board.turn)
                cp = pov.score(mate_score=100_000)
                mate = pov.mate()
                pv = info.get("pv", [])
                return {
                    "score_cp": int(cp) if cp is not None else 0,
                    "mate": mate,
                    "best_move": pv[0].uci() if pv else None,
                    "pv": [move.uci() for move in pv[:5]],
                    "depth": info.get("depth"),
                    "nodes": info.get("nodes"),
                }
            except (chess.engine.EngineError, OSError, TimeoutError) as exc:
                self._failed = True
                self.close()
                print(f"Stockfish unavailable after error: {exc}")
                return None

    def choose_move(self, board: chess.Board, *, depth: int, time_limit: float) -> chess.Move | None:
        result = self.analyse(board, depth=depth, time_limit=time_limit)
        if not result or not result["best_move"]:
            return None
        move = chess.Move.from_uci(result["best_move"])
        return move if move in board.legal_moves else None

    def close(self) -> None:
        if self._engine is not None:
            try:
                self._engine.quit()
            except Exception:
                pass
            self._engine = None


stockfish = StockfishAdapter()
