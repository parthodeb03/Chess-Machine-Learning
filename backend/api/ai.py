"""AI-level and policy prediction API."""
from __future__ import annotations

import chess
from fastapi import APIRouter, Depends, HTTPException

from backend.ai.levels import LevelFactory
from backend.ai.player import ai_player
from backend.api.deps import get_current_user
from backend.analytics.move_analysis import estimate_wdl
from backend.chess_engine.search import SearchEngine, mate_in
from backend.machine_learning.policy import policy_service
from backend.models.models import User
from backend.patterns.adapter import stockfish
from backend.schemas.requests import AnalyzeFenRequest, ChooseMoveRequest

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/difficulty")
def difficulty():
    return {
        "levels": [
            {
                "level": c.level,
                "name": c.name,
                "algorithm": c.algorithm,
                "strategy": c.strategy,
                "depth": c.depth,
                "uses_stockfish": c.use_stockfish,
            }
            for c in LevelFactory.all()
        ],
        "models": policy_service.available_models(),
        "stockfish_available": stockfish.available,
    }


@router.post("/choose-move")
def choose_move(payload: ChooseMoveRequest, user: User = Depends(get_current_user)):
    board = _board(payload.fen)
    if board.is_game_over(claim_draw=True):
        raise HTTPException(status_code=422, detail="Position is already finished")
    result = ai_player.choose(board, payload.level, user.profile.behavior or {})
    return {
        "uci": result.move.uci(),
        "san": board.san(result.move),
        "source": result.source,
        "thinking_ms": result.thinking_ms,
        "policy_used": result.policy_used,
        "depth": result.search_depth,
    }


@router.post("/analyze")
def analyze(payload: AnalyzeFenRequest, user: User = Depends(get_current_user)):
    board = _board(payload.fen)
    if board.is_game_over(claim_draw=True):
        outcome = board.outcome(claim_draw=True)
        return {
            "best_uci": None,
            "best_san": None,
            "eval_cp": 0,
            "mate": None,
            "wdl": estimate_wdl(0),
            "game_over": True,
            "winner": "white" if outcome.winner == chess.WHITE else "black" if outcome.winner == chess.BLACK else None,
        }
    engine = SearchEngine(time_limit=1.2, node_limit=45_000, quiescence=True)
    result = engine.search(board, 3)
    policy = policy_service.predict(board, payload.level)
    candidates = sorted(policy.items(), key=lambda item: item[1], reverse=True)[:5]
    best_move = result.move
    white_eval = result.score_cp if board.turn == chess.WHITE else -result.score_cp
    white_mate = mate_in(result.score_cp) if board.turn == chess.WHITE else (-mate_in(result.score_cp) if mate_in(result.score_cp) else None)
    return {
        "best_uci": best_move.uci() if best_move else None,
        "best_san": board.san(best_move) if best_move else None,
        "eval_cp": white_eval,
        "score_for_side_to_move_cp": result.score_cp,
        "mate": white_mate,
        "wdl": estimate_wdl(white_eval, white_mate),
        "nodes": result.nodes,
        "depth": result.depth,
        "policy_candidates": [
            {
                "uci": uci,
                "san": board.san(chess.Move.from_uci(uci)) if chess.Move.from_uci(uci) in board.legal_moves else None,
                "probability": round(prob, 4),
            }
            for uci, prob in candidates
        ],
        "game_over": False,
        "stockfish_available": stockfish.available,
        "estimate_note": "Win/draw/black probabilities are heuristic estimates, not calibrated outcome probabilities.",
    }


def _board(fen: str) -> chess.Board:
    try:
        board = chess.Board(fen)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid FEN") from exc
    if not board.is_valid():
        raise HTTPException(status_code=422, detail="FEN describes an invalid position")
    return board
