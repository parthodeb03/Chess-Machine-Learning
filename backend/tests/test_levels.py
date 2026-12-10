from __future__ import annotations

import uuid

from backend.database.session import SessionLocal
from backend.models.models import Game, User
from backend.services.level_service import LevelService


def test_winning_unlocks_next_level_and_draw_does_not(client, auth_headers):
    profile = client.get("/api/auth/profile", headers=auth_headers).json()
    db = SessionLocal()
    try:
        user = db.get(User, profile["id"])
        game = Game(
            id=str(uuid.uuid4()),
            user_id=user.id,
            level=1,
            player_color="white",
            status="white_win",
            result="white_win",
            fen="8/8/8/8/8/8/8/8 w - - 0 1",
            pgn="",
        )
        db.add(game)
        db.flush()
        LevelService().record_game_result(db, game, "win")
        db.commit()
    finally:
        db.close()

    levels = client.get("/api/levels", headers=auth_headers).json()["levels"]
    assert levels[0]["status"] == "completed"
    assert levels[1]["status"] == "available"
    assert levels[1]["attempts"] == 0

    db = SessionLocal()
    try:
        user = db.get(User, profile["id"])
        game = Game(
            id=str(uuid.uuid4()),
            user_id=user.id,
            level=2,
            player_color="white",
            status="draw",
            result="draw",
            fen="8/8/8/8/8/8/8/8 w - - 0 1",
            pgn="",
        )
        db.add(game)
        db.flush()
        LevelService().record_game_result(db, game, "draw")
        db.commit()
    finally:
        db.close()

    levels = client.get("/api/levels", headers=auth_headers).json()["levels"]
    assert levels[1]["draws"] == 1
    assert levels[2]["status"] == "locked"
