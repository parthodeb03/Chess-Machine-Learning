"""Repository pattern for game aggregates."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.models.models import Game, Move


class GameRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, game: Game) -> Game:
        self.db.add(game)
        self.db.flush()
        return game

    def get(self, game_id: str, user_id: int) -> Game | None:
        return self.db.scalar(
            select(Game)
            .where(Game.id == game_id, Game.user_id == user_id)
            .options(joinedload(Game.moves).joinedload(Move.analysis))
        )

    def list_for_user(self, user_id: int, limit: int = 30) -> list[Game]:
        return list(
            self.db.scalars(
                select(Game)
                .where(Game.user_id == user_id)
                .order_by(Game.started_at.desc())
                .limit(limit)
            )
        )

    def latest_for_user(self, user_id: int, limit: int = 20) -> list[Game]:
        return self.list_for_user(user_id, limit)
