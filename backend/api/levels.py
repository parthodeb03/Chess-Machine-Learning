"""Difficulty levels and progression API."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.ai.levels import LevelFactory
from backend.api.deps import get_current_user
from backend.database.session import get_db
from backend.models.models import User
from backend.patterns.adapter import stockfish
from backend.repositories.level_repository import LevelRepository

router = APIRouter(prefix="/api/levels", tags=["levels"])


@router.get("")
def levels(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repository = LevelRepository(db)
    repository.ensure_progress(user.id)
    db.commit()
    progress = {p.level_id: p for p in repository.progress_for_user(user.id)}
    definitions = {d.id: d for d in repository.definitions()}
    result = []
    for config in LevelFactory.all():
        p = progress.get(config.level)
        d = definitions.get(config.level)
        result.append({
            "id": config.level,
            "title": config.name,
            "algorithm": config.algorithm,
            "description": config.description,
            "strategy": config.strategy,
            "search_depth": config.depth,
            "uses_policy": config.use_policy,
            "uses_stockfish": config.use_stockfish,
            "adaptive": config.adaptive,
            "status": p.status if p else "locked",
            "attempts": p.attempts if p else 0,
            "wins": p.wins if p else 0,
            "losses": p.losses if p else 0,
            "draws": p.draws if p else 0,
            "best_result": p.best_result if p else None,
            "config": d.config if d else {},
            "lock_reason": None if p and p.status != "locked" else "Win the previous level to unlock",
        })
    return {
        "levels": result,
        "highest_unlocked": user.profile.highest_unlocked,
        "current_level": user.profile.current_level,
        "stockfish_available": stockfish.available,
        "pass_rule": "Win a game at the current level to unlock the next one.",
    }


@router.get("/progress")
def progress(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repository = LevelRepository(db)
    rows = repository.ensure_progress(user.id)
    db.commit()
    return {
        "current_level": user.profile.current_level,
        "highest_unlocked": user.profile.highest_unlocked,
        "progress": [
            {
                "level": row.level_id,
                "status": row.status,
                "attempts": row.attempts,
                "wins": row.wins,
                "losses": row.losses,
                "draws": row.draws,
                "completed_at": row.completed_at.isoformat() if row.completed_at else None,
            }
            for row in rows
        ],
    }
