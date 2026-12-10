"""Game API: creation, legal moves, undo/redo, restart, and analysis."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user
from backend.database.session import get_db
from backend.models.models import Game, User
from backend.schemas.requests import GameCreateRequest, MoveRequest, PgnImportRequest
from backend.services.game_service import GameError, GameService

router = APIRouter(prefix="/api/games", tags=["games"])


def _summary(game: Game) -> dict:
    return {
        "id": game.id,
        "level": game.level,
        "status": game.status,
        "result": game.result,
        "player_color": game.player_color,
        "source": game.source,
        "move_count": len(game.moves),
        "started_at": game.started_at.isoformat() if game.started_at else None,
        "completed_at": game.completed_at.isoformat() if game.completed_at else None,
        "pgn": game.pgn,
    }


@router.get("")
def list_games(limit: int = 30, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))
    service = GameService(db)
    games = service.games.list_for_user(user.id, limit)
    return {"games": [_summary(game) for game in games]}


@router.post("", status_code=201)
def create_game(
    payload: GameCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        game = GameService(db).create_game(user, payload.level, payload.player_color)
    except GameError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return GameService(db).state(game)


@router.post("/import-pgn", status_code=201)
def import_pgn(
    payload: PgnImportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        service = GameService(db)
        game = service.import_pgn(user, payload.pgn, payload.player_color)
        return service.state(game)
    except GameError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/{game_id}")
def get_game(game_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        service = GameService(db)
        return service.state(service.get_game(user, game_id))
    except GameError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/{game_id}/move")
def play_move(
    game_id: str,
    payload: MoveRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return GameService(db).play_player_move(user, game_id, payload.uci, payload.promotion)
    except GameError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/{game_id}/undo")
def undo(game_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return GameService(db).undo(user, game_id)
    except GameError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/{game_id}/redo")
def redo(game_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return GameService(db).redo(user, game_id)
    except GameError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/{game_id}/restart")
def restart(game_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return GameService(db).restart(user, game_id)
    except GameError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/{game_id}/analysis")
def analysis(game_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        service = GameService(db)
        state = service.state(service.get_game(user, game_id))
    except GameError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    player_moves = [m for m in state["moves"] if m["is_player_move"]]
    counts: dict[str, int] = {}
    for move in player_moves:
        quality = move["quality"] or "Unclassified"
        counts[quality] = counts.get(quality, 0) + 1
    total_cpl = sum(int(m["cp_loss"] or 0) for m in player_moves)
    return {
        "game_id": state["id"],
        "eval_history": state["eval_history"],
        "quality_counts": counts,
        "average_centipawn_loss": round(total_cpl / len(player_moves), 1) if player_moves else 0,
        "moves": state["moves"],
    }


@router.get("/{game_id}/pgn", response_class=PlainTextResponse)
def export_pgn(game_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        service = GameService(db)
        game = service.get_game(user, game_id)
        return PlainTextResponse(game.pgn or service.state(game)["pgn"], media_type="application/x-chess-pgn")
    except GameError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
