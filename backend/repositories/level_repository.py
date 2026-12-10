"""Repository pattern for level definitions and user progress."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.models.models import LevelDefinition, LevelProgress


class LevelRepository:
    def __init__(self, db: Session):
        self.db = db

    def definitions(self) -> list[LevelDefinition]:
        return list(self.db.scalars(select(LevelDefinition).order_by(LevelDefinition.sort_order)))

    def progress_for_user(self, user_id: int) -> list[LevelProgress]:
        return list(
            self.db.scalars(
                select(LevelProgress)
                .where(LevelProgress.user_id == user_id)
                .options(joinedload(LevelProgress.level))
                .order_by(LevelProgress.level_id)
            )
        )

    def get_progress(self, user_id: int, level_id: int) -> LevelProgress | None:
        return self.db.scalar(
            select(LevelProgress).where(
                LevelProgress.user_id == user_id,
                LevelProgress.level_id == level_id,
            )
        )

    def ensure_progress(self, user_id: int) -> list[LevelProgress]:
        definitions = self.definitions()
        existing = {p.level_id: p for p in self.progress_for_user(user_id)}
        for definition in definitions:
            if definition.id not in existing:
                progress = LevelProgress(
                    user_id=user_id,
                    level_id=definition.id,
                    status="available" if definition.id == 1 else "locked",
                )
                self.db.add(progress)
                existing[definition.id] = progress
        self.db.flush()
        return [existing[i] for i in sorted(existing)]

    def is_unlocked(self, user_id: int, level_id: int) -> bool:
        progress = self.get_progress(user_id, level_id)
        return bool(progress and progress.status in {"available", "completed"})
