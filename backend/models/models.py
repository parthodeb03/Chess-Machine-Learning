"""Relational domain model.

The database is intentionally normalized around users, games, level progress,
learning attempts, and versioned ML artefacts.  Model binaries live on disk;
the database stores metadata and paths only.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_guest: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profile: Mapped["PlayerProfile"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    games: Mapped[list["Game"]] = relationship(back_populates="user")
    level_progress: Mapped[list["LevelProgress"]] = relationship(back_populates="user")
    lesson_attempts: Mapped[list["LessonAttempt"]] = relationship(back_populates="user")
    skills: Mapped[list["PlayerSkillStats"]] = relationship(back_populates="user")


class PlayerProfile(Base):
    __tablename__ = "player_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    display_name: Mapped[str] = mapped_column(String(80))
    current_level: Mapped[int] = mapped_column(Integer, default=1)
    highest_unlocked: Mapped[int] = mapped_column(Integer, default=1)
    total_games: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    losses: Mapped[int] = mapped_column(Integer, default=0)
    draws: Mapped[int] = mapped_column(Integer, default=0)
    behavior: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    user: Mapped[User] = relationship(back_populates="profile")


class LevelDefinition(Base):
    __tablename__ = "levels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True)
    title: Mapped[str] = mapped_column(String(100))
    algorithm: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    sort_order: Mapped[int] = mapped_column(Integer, default=1)

    progress: Mapped[list["LevelProgress"]] = relationship(back_populates="level")


class LevelProgress(Base):
    __tablename__ = "level_progress"
    __table_args__ = (UniqueConstraint("user_id", "level_id", name="uq_user_level"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("levels.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), default="locked")  # locked/available/completed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    losses: Mapped[int] = mapped_column(Integer, default=0)
    draws: Mapped[int] = mapped_column(Integer, default=0)
    best_result: Mapped[str | None] = mapped_column(String(20), nullable=True)
    unlocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="level_progress")
    level: Mapped[LevelDefinition] = relationship(back_populates="progress")


class Game(Base):
    __tablename__ = "games"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    level: Mapped[int] = mapped_column(Integer, default=1, index=True)
    source: Mapped[str] = mapped_column(String(20), default="ai", index=True)
    player_color: Mapped[str] = mapped_column(String(5), default="white")
    status: Mapped[str] = mapped_column(String(30), default="in_progress", index=True)
    result: Mapped[str | None] = mapped_column(String(30), nullable=True)
    pgn: Mapped[str] = mapped_column(Text, default="")
    fen: Mapped[str] = mapped_column(String(120))
    ai_thinking_ms: Mapped[int] = mapped_column(Integer, default=0)
    redo_stack: Mapped[list[str]] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="games")
    moves: Mapped[list["Move"]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="Move.ply",
    )


class Move(Base):
    __tablename__ = "moves"
    __table_args__ = (UniqueConstraint("game_id", "ply", name="uq_game_ply"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    ply: Mapped[int] = mapped_column(Integer)
    move_number: Mapped[int] = mapped_column(Integer)
    side: Mapped[str] = mapped_column(String(5))
    san: Mapped[str] = mapped_column(String(20))
    uci: Mapped[str] = mapped_column(String(10))
    fen_before: Mapped[str] = mapped_column(String(120))
    fen_after: Mapped[str] = mapped_column(String(120))
    is_player_move: Mapped[bool] = mapped_column(Boolean, default=True)
    quality: Mapped[str | None] = mapped_column(String(30), nullable=True)
    cp_loss: Mapped[int | None] = mapped_column(Integer, nullable=True)
    eval_cp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    game: Mapped[Game] = relationship(back_populates="moves")
    analysis: Mapped["MoveAnalysis"] = relationship(
        back_populates="move", cascade="all, delete-orphan", uselist=False
    )


class MoveAnalysis(Base):
    __tablename__ = "move_analysis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    move_id: Mapped[int] = mapped_column(
        ForeignKey("moves.id", ondelete="CASCADE"), unique=True, index=True
    )
    best_uci: Mapped[str | None] = mapped_column(String(10), nullable=True)
    best_eval_cp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    played_eval_cp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    centipawn_loss: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quality: Mapped[str | None] = mapped_column(String(30), nullable=True)
    tactical_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    wdl: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)

    move: Mapped[Move] = relationship(back_populates="analysis")


class LessonCategory(Base):
    __tablename__ = "lesson_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    icon: Mapped[str] = mapped_column(String(30), default="♟")
    sort_order: Mapped[int] = mapped_column(Integer, default=1)

    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="category", order_by="Lesson.sort_order"
    )


class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("lesson_categories.id"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    difficulty: Mapped[str] = mapped_column(String(20), default="Beginner")
    objective: Mapped[str] = mapped_column(Text)
    concept: Mapped[str] = mapped_column(Text)
    fen: Mapped[str] = mapped_column(String(120))
    demonstration: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    solution_moves: Mapped[list[str]] = mapped_column(JSON, default=list)
    practice_fen: Mapped[str] = mapped_column(String(120))
    practice_solution: Mapped[list[str]] = mapped_column(JSON, default=list)
    explanation: Mapped[str] = mapped_column(Text)
    alternatives: Mapped[str] = mapped_column(Text, default="")
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=8)
    sort_order: Mapped[int] = mapped_column(Integer, default=1)

    category: Mapped[LessonCategory] = relationship(back_populates="lessons")
    attempts: Mapped[list["LessonAttempt"]] = relationship(back_populates="lesson")


class LessonAttempt(Base):
    __tablename__ = "lesson_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    answers: Mapped[list[str]] = mapped_column(JSON, default=list)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="lesson_attempts")
    lesson: Mapped[Lesson] = relationship(back_populates="attempts")


class PlayerSkillStats(Base):
    __tablename__ = "player_skill_stats"
    __table_args__ = (UniqueConstraint("user_id", "category_slug", name="uq_user_skill"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category_slug: Mapped[str] = mapped_column(String(50))
    score: Mapped[float] = mapped_column(Float, default=0.0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    user: Mapped[User] = relationship(back_populates="skills")


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), index=True)
    algorithm: Mapped[str] = mapped_column(String(80))
    path: Mapped[str] = mapped_column(String(255))
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    training_runs: Mapped[list["TrainingHistory"]] = relationship(back_populates="model")


class TrainingHistory(Base):
    __tablename__ = "training_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    dataset_rows: Mapped[int] = mapped_column(Integer, default=0)
    train_rows: Mapped[int] = mapped_column(Integer, default=0)
    validation_rows: Mapped[int] = mapped_column(Integer, default=0)
    test_rows: Mapped[int] = mapped_column(Integer, default=0)
    params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    model: Mapped[ModelVersion | None] = relationship(back_populates="training_runs")
