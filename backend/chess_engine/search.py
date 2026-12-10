"""Minimax with alpha-beta pruning, move ordering, and quiescence search."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import chess

from backend.chess_engine.evaluation import PIECE_VALUES, evaluate

MATE_SCORE = 100_000
INF = 1_000_000


class SearchAborted(Exception):
    pass


@dataclass
class SearchResult:
    move: chess.Move | None
    score_cp: int
    depth: int
    nodes: int
    pv: list[str] = field(default_factory=list)
    elapsed_ms: int = 0
    timed_out: bool = False
    root_scores: dict[str, int] = field(default_factory=dict)


class SearchEngine:
    """A deterministic, bounded classical search.

    Determinism is deliberate: level behaviour and benchmark results should be
    reproducible. Weak levels add controlled randomness in AIPlayer instead of
    hiding it inside the search.
    """

    def __init__(
        self,
        *,
        time_limit: float = 2.0,
        node_limit: int = 150_000,
        quiescence: bool = True,
    ) -> None:
        self.time_limit = time_limit
        self.node_limit = node_limit
        self.quiescence_enabled = quiescence
        self._deadline = 0.0
        self._nodes = 0
        self._start = 0.0
        self._aborted = False

    def search(
        self,
        board: chess.Board,
        depth: int,
        *,
        policy: dict[str, float] | None = None,
        root_bias: dict[str, int] | None = None,
    ) -> SearchResult:
        self._start = time.monotonic()
        self._deadline = self._start + max(0.05, self.time_limit)
        self._nodes = 0
        self._aborted = False
        policy = policy or {}
        root_bias = root_bias or {}

        if board.is_game_over(claim_draw=True):
            return self._terminal_result(board)

        legal = list(board.legal_moves)
        if not legal:
            return self._terminal_result(board)

        ordered = self._ordered(board, legal, policy)
        best_move = ordered[0]
        best_score = -INF
        best_pv: list[str] = []
        best_root_scores: dict[str, int] = {}
        completed_depth = 0

        for current_depth in range(1, max(1, depth) + 1):
            try:
                score, pv, root_scores = self._root_search(
                    board, current_depth, policy, root_bias, ordered
                )
                best_score = score
                best_move = chess.Move.from_uci(pv[0]) if pv else best_move
                best_pv = pv
                best_root_scores = root_scores
                completed_depth = current_depth
            except SearchAborted:
                self._aborted = True
                break
            if abs(best_score) >= MATE_SCORE - 100:
                break
            if time.monotonic() >= self._deadline:
                self._aborted = True
                break

        elapsed_ms = int((time.monotonic() - self._start) * 1000)
        if best_score == -INF:
            best_score = evaluate(board)
        return SearchResult(
            move=best_move,
            score_cp=_clamp_score(best_score),
            depth=completed_depth or (1 if depth else 0),
            nodes=self._nodes,
            pv=best_pv,
            elapsed_ms=elapsed_ms,
            timed_out=self._aborted,
            root_scores=best_root_scores,
        )

    def _root_search(
        self,
        board: chess.Board,
        depth: int,
        policy: dict[str, float],
        root_bias: dict[str, int],
        legal: list[chess.Move],
    ) -> tuple[int, list[str], dict[str, int]]:
        alpha, beta = -INF, INF
        best_score = -INF
        best_line: list[str] = []
        root_scores: dict[str, int] = {}
        for move in legal:
            self._tick()
            board.push(move)
            try:
                child = self._negamax(board, depth - 1, -beta, -alpha, 1, policy)
            finally:
                board.pop()
            raw_score = -child
            score = raw_score + root_bias.get(move.uci(), 0)
            root_scores[move.uci()] = raw_score
            if score > best_score:
                best_score = score
                best_line = [move.uci()]
            if score > alpha:
                alpha = score
        return best_score, best_line, root_scores

    def _negamax(
        self,
        board: chess.Board,
        depth: int,
        alpha: int,
        beta: int,
        ply: int,
        policy: dict[str, float],
    ) -> int:
        self._tick()
        if board.is_checkmate():
            return -MATE_SCORE + ply
        if board.is_game_over(claim_draw=True):
            return 0
        if depth <= 0:
            return self._quiescence(board, alpha, beta, ply, 0) if self.quiescence_enabled else evaluate(board) * (1 if board.turn else -1)

        moves = list(board.legal_moves)
        # A null-window search is intentionally avoided so that weak depths
        # remain understandable and reproducible for experiments.
        moves = self._ordered(board, moves, policy)
        best = -INF
        for move in moves:
            board.push(move)
            try:
                score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1, policy)
            finally:
                board.pop()
            if score > best:
                best = score
            if score > alpha:
                alpha = score
            if alpha >= beta:
                break
        return best

    def _quiescence(self, board: chess.Board, alpha: int, beta: int, ply: int, qdepth: int) -> int:
        self._tick()
        if board.is_checkmate():
            return -MATE_SCORE + ply
        stand_pat = evaluate(board) * (1 if board.turn == chess.WHITE else -1)
        if stand_pat >= beta:
            return beta
        if alpha < stand_pat:
            alpha = stand_pat
        if qdepth >= 4:
            return alpha

        captures = [
            move
            for move in board.legal_moves
            if board.is_capture(move) or move.promotion
        ]
        captures.sort(key=lambda m: self._capture_order(board, m), reverse=True)
        for move in captures:
            board.push(move)
            try:
                score = -self._quiescence(board, -beta, -alpha, ply + 1, qdepth + 1)
            finally:
                board.pop()
            if score >= beta:
                return beta
            if score > alpha:
                alpha = score
        return alpha

    def _tick(self) -> None:
        self._nodes += 1
        if self._nodes > self.node_limit:
            raise SearchAborted
        if self._nodes % 1024 == 0 and time.monotonic() >= self._deadline:
            raise SearchAborted

    def _ordered(
        self,
        board: chess.Board,
        moves: list[chess.Move],
        policy: dict[str, float],
    ) -> list[chess.Move]:
        def key(move: chess.Move) -> float:
            score = 0.0
            if board.is_capture(move):
                score += 100_000
                score += self._capture_order(board, move)
            if move.promotion:
                score += 90_000 + PIECE_VALUES.get(move.promotion, 0)
            if board.gives_check(move):
                score += 1_000
            score += policy.get(move.uci(), 0.0) * 500_000
            # Prefer central development as a final stable tie-breaker.
            target = move.to_square
            center_distance = abs(chess.square_file(target) - 3.5) + abs(chess.square_rank(target) - 3.5)
            score += max(0.0, 7 - center_distance)
            return score

        return sorted(moves, key=key, reverse=True)

    @staticmethod
    def _capture_order(board: chess.Board, move: chess.Move) -> int:
        victim = board.piece_at(move.to_square)
        attacker = board.piece_at(move.from_square)
        if victim is None:
            return 0
        return PIECE_VALUES.get(victim.piece_type, 0) * 10 - PIECE_VALUES.get(
            attacker.piece_type if attacker else chess.PAWN, 0
        )

    def _terminal_result(self, board: chess.Board) -> SearchResult:
        outcome = board.outcome(claim_draw=True)
        if outcome is None:
            score = evaluate(board)
        elif outcome.winner is None:
            score = 0
        elif outcome.winner == board.turn:
            score = MATE_SCORE
        else:
            score = -MATE_SCORE
        return SearchResult(None, _clamp_score(score), 0, 0, [], 0, False, {})


def _clamp_score(score: int) -> int:
    if score > MATE_SCORE:
        return MATE_SCORE
    if score < -MATE_SCORE:
        return -MATE_SCORE
    return score


def mate_in(score_cp: int) -> int | None:
    """Convert a search score near mate into signed mate distance if present."""
    if abs(score_cp) < MATE_SCORE - 1_000:
        return None
    plies = MATE_SCORE - abs(score_cp)
    moves = max(1, (plies + 1) // 2)
    return moves if score_cp > 0 else -moves
