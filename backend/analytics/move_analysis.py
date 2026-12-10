"""Engine-assisted move classification and probability estimates.

Important distinction: move quality is derived from search scores.  Tactical
tags are descriptive and independent.  Probabilities are *estimates* derived
from a logistic mapping, not calibrated tournament probabilities.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import chess

from backend.chess_engine.evaluation import PIECE_VALUES
from backend.chess_engine.search import SearchEngine, SearchResult, mate_in


@dataclass
class AnalysisResult:
    best_uci: str | None
    best_eval_cp: int | None
    played_eval_cp: int | None
    centipawn_loss: int
    quality: str
    tactical_tags: list[str] = field(default_factory=list)
    wdl: dict[str, float] = field(default_factory=dict)
    explanation: str = ""
    best_san: str | None = None


THRESHOLDS = [
    (10, "Best"),
    (30, "Excellent"),
    (60, "Good"),
    (100, "Inaccuracy"),
    (200, "Mistake"),
    (10_000, "Blunder"),
]


def score_for_player(score_cp: int, player_color: chess.Color) -> int:
    """Convert a side-to-move score into the mover's perspective."""
    return score_cp if player_color == chess.WHITE else -score_cp


def estimate_wdl(eval_cp: int, mate: int | None = None) -> dict[str, float]:
    """Map an evaluation to normalized White/Draw/Black estimates.

    The mapping is deliberately smooth and documented as an estimate.  It is
    not a trained outcome model and the UI labels it accordingly.
    """
    if mate is not None:
        if mate > 0:
            probs = {"white": 0.995, "draw": 0.004, "black": 0.001}
        else:
            probs = {"white": 0.001, "draw": 0.004, "black": 0.995}
        return probs

    cp = max(-1500, min(1500, eval_cp))
    white_raw = 1.0 / (1.0 + math.exp(-cp / 300.0))
    black_raw = 1.0 / (1.0 + math.exp(cp / 300.0))
    draw_raw = 0.55 * math.exp(-((cp / 500.0) ** 2)) + 0.035
    total = white_raw + black_raw + draw_raw
    white = white_raw / total
    black = black_raw / total
    draw = draw_raw / total
    # Normalize after rounding so the display always sums to 1.0.
    white = round(white, 4)
    black = round(black, 4)
    draw = round(1.0 - white - black, 4)
    return {"white": white, "draw": draw, "black": black}


def _classification(cp_loss: int) -> str:
    for limit, label in THRESHOLDS:
        if cp_loss <= limit:
            return label
    return "Blunder"


def _is_forced(board: chess.Board) -> bool:
    return board.legal_moves.count() == 1


def _tactical_tags(board_before: chess.Board, move: chess.Move, board_after: chess.Board) -> list[str]:
    tags: list[str] = []
    moved = board_before.piece_at(move.from_square)
    captured = board_before.piece_at(move.to_square)
    if board_after.is_check():
        tags.append("check")
    if captured:
        tags.append("capture")
    if move.promotion:
        tags.append("promotion")
    if board_before.is_castling(move):
        tags.append("castling")
    if board_after.is_checkmate():
        tags.append("checkmate")
    if len(board_after.checkers()) >= 2:
        tags.append("double_check")
    elif board_after.is_check() and move.to_square not in board_after.checkers():
        tags.append("discovered_check")

    # Fork: the moved piece attacks at least two valuable enemy targets.
    if moved is not None:
        enemy = not moved.color
        targets = [
            square
            for square in board_after.attacks(move.to_square)
            if (piece := board_after.piece_at(square))
            and piece.color == enemy
            and (piece.piece_type != chess.PAWN or square == board_after.king(enemy))
        ]
        valuable = [s for s in targets if s == board_after.king(enemy) or
                    PIECE_VALUES[board_after.piece_at(s).piece_type] >= 300]
        if len(valuable) >= 2:
            tags.append("fork")

    # Pin against the enemy king.
    enemy = not board_before.turn
    for square, piece in board_after.piece_map().items():
        if piece.color == enemy and piece.piece_type != chess.KING:
            if board_after.is_pinned(enemy, square):
                tags.append("pin")
                break

    # Skewer: a sliding piece attacks a valuable piece with another piece
    # behind it on the same ray. Kept intentionally conservative.
    for square in board_after.attackers(not board_before.turn, move.to_square):
        attacker = board_after.piece_at(square)
        if attacker and attacker.piece_type in {chess.BISHOP, chess.ROOK, chess.QUEEN}:
            target = board_after.piece_at(move.to_square)
            if target and target.piece_type in {chess.KING, chess.QUEEN}:
                if _has_piece_behind(board_after, square, move.to_square):
                    tags.append("skewer")
                    break

    # Sacrifice heuristic: a minor/rook/queen is left attacked after giving up
    # material. This is a heuristic, not proof of a sound sacrifice.
    if moved and moved.piece_type not in {chess.PAWN, chess.KING}:
        own_value = PIECE_VALUES[moved.piece_type]
        captured_value = PIECE_VALUES[captured.piece_type] if captured else 0
        enemy_attackers = board_after.attackers(not moved.color, move.to_square)
        defended = bool(board_after.attackers(moved.color, move.to_square))
        if enemy_attackers and own_value >= captured_value + 200 and not defended:
            tags.append("sacrifice")

    if board_after.is_check():
        king_square = board_after.king(not board_after.turn)
        if king_square is not None and chess.square_rank(king_square) in {0, 7}:
            tags.append("back_rank_pressure")

    return sorted(set(tags))


def _has_piece_behind(board: chess.Board, from_square: int, through_square: int) -> bool:
    """True if a piece lies behind `through_square` on the same ray."""
    df = chess.square_file(through_square) - chess.square_file(from_square)
    dr = chess.square_rank(through_square) - chess.square_rank(from_square)
    if df and dr and abs(df) != abs(dr):
        return False
    step_f = (df > 0) - (df < 0)
    step_r = (dr > 0) - (dr < 0)
    file, rank = chess.square_file(through_square) + step_f, chess.square_rank(through_square) + step_r
    while 0 <= file < 8 and 0 <= rank < 8:
        if board.piece_at(chess.square(file, rank)):
            return True
        file += step_f
        rank += step_r
    return False


def _material_signature(board: chess.Board, color: chess.Color) -> int:
    total = 0
    for piece in board.piece_map().values():
        if piece.color == color:
            total += PIECE_VALUES[piece.piece_type]
    return total


def analyze_played_move(
    board_before: chess.Board,
    move: chess.Move,
    *,
    depth: int = 2,
    time_limit: float = 0.8,
    node_limit: int = 40_000,
) -> AnalysisResult:
    """Score a move before and after it is played.

    The board is not mutated permanently. This routine uses the same bounded
    search for both sides so centipawn loss is comparable across the game.
    """
    mover = board_before.turn
    pre_engine = SearchEngine(time_limit=time_limit, node_limit=node_limit, quiescence=True)
    best_result = pre_engine.search(board_before, depth)
    best_move = best_result.move
    best_score_stm = best_result.score_cp
    best_for_mover = score_for_player(best_score_stm, mover)

    board_after = board_before.copy(stack=False)
    board_after.push(move)
    post_engine = SearchEngine(time_limit=time_limit, node_limit=node_limit, quiescence=True)
    post_result = post_engine.search(board_after, depth)
    post_score_stm = post_result.score_cp
    played_for_mover = score_for_player(post_score_stm, not mover)

    mate_before = mate_in(best_score_stm)
    cp_loss = max(0, best_for_mover - played_for_mover)
    if mate_before is not None and mate_before > 0 and not board_after.is_checkmate():
        cp_loss = max(cp_loss, 900)
    if mate_before is not None and mate_before < 0 and abs(played_for_mover) < 800:
        # Already lost; a forced mate against the mover is not their blunder.
        cp_loss = min(cp_loss, 200)

    quality = _classification(cp_loss)
    forced = _is_forced(board_before)
    tags = _tactical_tags(board_before, move, board_after)
    if forced and quality in {"Inaccuracy", "Mistake", "Blunder"}:
        quality = "Good"

    # Great: the best move is clearly better than every alternative at the
    # same search depth. The root scores are already available from the search.
    if best_move is not None and move == best_move and not forced and best_result.root_scores:
        alternatives = [
            score_for_player(score, board_before.turn)
            for uci, score in best_result.root_scores.items()
            if uci != best_move.uci()
        ]
        second = max(alternatives) if alternatives else None
        if second is not None and best_for_mover - second >= 120 and abs(best_for_mover) >= 100:
            quality = "Great"

    # Brilliant: sound-looking material investment and clearly winning. This is
    # intentionally conservative and documented as a heuristic.
    if (
        best_move is not None
        and move == best_move
        and "sacrifice" in tags
        and not forced
        and best_for_mover >= 150
        and not board_after.is_checkmate()
    ):
        quality = "Brilliant"

    if best_for_mover >= 250 and played_for_mover < 100 and cp_loss >= 150:
        quality = "Missed Win"
    elif quality == "Blunder" and _is_blind_spot(board_before, move, board_after):
        quality = "Blind Spot"

    best_san = board_before.san(best_move) if best_move else None
    played_san = board_before.san(move)
    explanation = _explain(quality, cp_loss, best_san, played_san, tags)
    # WDL is stored from White's perspective, independent of who moved.
    white_eval = post_score_stm if board_after.turn == chess.WHITE else -post_score_stm
    post_mate_stm = mate_in(post_score_stm)
    white_mate = post_mate_stm if board_after.turn == chess.WHITE else (-post_mate_stm if post_mate_stm else None)
    wdl = estimate_wdl(white_eval, white_mate)

    return AnalysisResult(
        best_uci=best_move.uci() if best_move else None,
        best_eval_cp=best_for_mover,
        played_eval_cp=played_for_mover,
        centipawn_loss=cp_loss,
        quality=quality,
        tactical_tags=tags,
        wdl=wdl,
        explanation=explanation,
        best_san=best_san,
    )


def _is_blind_spot(before: chess.Board, move: chess.Move, after: chess.Board) -> bool:
    """Conservative tactical-oversight heuristic.

    A blind spot is a large loss where the opponent's obvious reply is a
    capture or check. It is not a claim that the player failed to see a
    specific line beyond what the analysis can prove.
    """
    if not after.is_check() and not any(after.is_capture(m) for m in after.legal_moves):
        return False
    return True


def _explain(quality: str, cp_loss: int, best_san: str | None, played_san: str, tags: list[str]) -> str:
    if quality in {"Best", "Excellent", "Great", "Brilliant"}:
        text = f"{played_san} is a strong choice."
    elif best_san and best_san != played_san:
        text = f"{played_san} lost {cp_loss} centipawns; {best_san} was stronger."
    else:
        text = f"{played_san} lost {cp_loss} centipawns versus the best line."
    if tags:
        text += f" Tactical notes: {', '.join(tags)}."
    return text
