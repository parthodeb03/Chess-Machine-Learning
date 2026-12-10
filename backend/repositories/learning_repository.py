"""Repository pattern for the Learning Academy."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.models.models import Lesson, LessonAttempt, LessonCategory, PlayerSkillStats


class LearningRepository:
    def __init__(self, db: Session):
        self.db = db

    def categories(self) -> list[LessonCategory]:
        return list(
            self.db.scalars(
                select(LessonCategory)
                .options(joinedload(LessonCategory.lessons))
                .order_by(LessonCategory.sort_order)
            ).unique()
        )

    def lessons(self, category: str | None = None) -> list[Lesson]:
        query = select(Lesson).options(joinedload(Lesson.category)).order_by(Lesson.sort_order)
        if category:
            query = query.join(LessonCategory).where(LessonCategory.slug == category)
        return list(self.db.scalars(query).unique())

    def lesson_by_slug(self, slug: str) -> Lesson | None:
        return self.db.scalar(
            select(Lesson).where(Lesson.slug == slug).options(joinedload(Lesson.category))
        )

    def attempts_for_user(self, user_id: int) -> list[LessonAttempt]:
        return list(
            self.db.scalars(
                select(LessonAttempt)
                .where(LessonAttempt.user_id == user_id)
                .order_by(LessonAttempt.attempted_at.desc())
            )
        )

    def skills_for_user(self, user_id: int) -> dict[str, PlayerSkillStats]:
        rows = self.db.scalars(
            select(PlayerSkillStats).where(PlayerSkillStats.user_id == user_id)
        )
        return {row.category_slug: row for row in rows}

    def ensure_skill(self, user_id: int, category_slug: str) -> PlayerSkillStats:
        row = self.db.scalar(
            select(PlayerSkillStats).where(
                PlayerSkillStats.user_id == user_id,
                PlayerSkillStats.category_slug == category_slug,
            )
        )
        if row is None:
            row = PlayerSkillStats(user_id=user_id, category_slug=category_slug)
            self.db.add(row)
            self.db.flush()
        return row
