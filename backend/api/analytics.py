"""Analytics API. Every number comes from persisted games, moves, or lessons."""
from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user
from backend.database.session import get_db
from backend.models.models import (
    Game,
    LessonAttempt,
    ModelVersion,
    Move,
    MoveAnalysis,
    TrainingHistory,
    User,
)
from backend.patterns.adapter import stockfish
from backend.repositories.level_repository import LevelRepository
from backend.services.learning_service import LearningService

router = APIRouter(prefix="/api", tags=["analytics"])

QUALITY_ORDER = [
    "Brilliant", "Great", "Best", "Excellent", "Good",
    "Inaccuracy", "Mistake", "Blunder", "Missed Win", "Blind Spot", "Unclassified",
]


@router.get("/analytics/overview")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = user.profile
    games = list(
        db.scalars(
            select(Game).where(Game.user_id == user.id).order_by(Game.started_at.desc()).limit(12)
        )
    )
    played = profile.total_games if profile else 0
    win_rate = round(profile.wins / played * 100, 1) if played else 0.0
    learning = LearningService(db).progress(user.id)
    levels = LevelRepository(db).progress_for_user(user.id)
    completed_levels = sum(1 for p in levels if p.status == "completed")
    return {
        "user": {
            "username": user.username,
            "display_name": profile.display_name if profile else user.username,
            "is_guest": user.is_guest,
        },
        "stats": {
            "total_games": played,
            "wins": profile.wins if profile else 0,
            "losses": profile.losses if profile else 0,
            "draws": profile.draws if profile else 0,
            "win_rate": win_rate,
            "current_level": profile.current_level if profile else 1,
            "highest_unlocked": profile.highest_unlocked if profile else 1,
            "levels_completed": completed_levels,
            "average_cpl": float((profile.behavior or {}).get("avg_centipawn_loss", 0)) if profile else 0,
            "lessons_completed": learning["completed_lessons"],
            "lessons_total": learning["total_lessons"],
        },
        "recent_games": [
            {
                "id": game.id,
                "level": game.level,
                "status": game.status,
                "result": game.result,
                "move_count": len(game.moves),
                "started_at": game.started_at.isoformat() if game.started_at else None,
            }
            for game in games
        ],
        "learning": learning,
        "stockfish_available": stockfish.available,
    }


@router.get("/analytics/move-quality")
def move_quality(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    moves = list(
        db.scalars(
            select(Move)
            .join(Game)
            .where(Game.user_id == user.id, Move.is_player_move.is_(True))
            .order_by(Move.created_at)
        )
    )
    counts = Counter(move.quality or "Unclassified" for move in moves)
    total = len(moves)
    avg_cpl = round(sum(move.cp_loss or 0 for move in moves) / total, 1) if total else 0
    tags: Counter[str] = Counter()
    analyses = db.scalars(
        select(MoveAnalysis).join(Move).join(Game).where(Game.user_id == user.id, Move.is_player_move.is_(True))
    )
    for analysis in analyses:
        tags.update(analysis.tactical_tags or [])
    return {
        "total_moves": total,
        "distribution": [
            {"quality": name, "count": counts.get(name, 0), "percent": round(counts.get(name, 0) / total * 100, 1) if total else 0}
            for name in QUALITY_ORDER if counts.get(name, 0) or name in {"Best", "Excellent", "Good", "Inaccuracy", "Mistake", "Blunder"}
        ],
        "average_centipawn_loss": avg_cpl,
        "tactical_tags": dict(tags.most_common()),
        "brilliant": counts.get("Brilliant", 0),
        "great": counts.get("Great", 0),
        "blunders": counts.get("Blunder", 0) + counts.get("Blind Spot", 0),
        "missed_wins": counts.get("Missed Win", 0),
    }


@router.get("/analytics/timeline")
def timeline(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    games = list(
        db.scalars(
            select(Game)
            .where(Game.user_id == user.id, Game.status != "in_progress")
            .order_by(Game.started_at.desc())
            .limit(14)
        )
    )
    points = []
    for game in reversed(games):
        player_moves = [m for m in game.moves if m.is_player_move]
        if not player_moves:
            continue
        cpl = sum(m.cp_loss or 0 for m in player_moves) / len(player_moves)
        points.append({
            "game_id": game.id,
            "level": game.level,
            "status": game.status,
            "date": game.started_at.isoformat() if game.started_at else None,
            "average_cpl": round(cpl, 1),
            "moves": len(player_moves),
            "blunders": sum(1 for m in player_moves if m.quality in {"Blunder", "Blind Spot"}),
        })
    attempts = list(
        db.scalars(
            select(LessonAttempt)
            .where(LessonAttempt.user_id == user.id)
            .order_by(LessonAttempt.attempted_at)
            .limit(50)
        )
    )
    return {
        "games": points,
        "lessons": [
            {
                "lesson_id": a.lesson_id,
                "score": a.score,
                "passed": a.passed,
                "date": a.attempted_at.isoformat() if a.attempted_at else None,
            }
            for a in attempts
        ],
    }


@router.get("/analytics/skills")
def skills(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    behavior = user.profile.behavior or {}
    measured = behavior.get("skills", {})
    defaults = {key: 50.0 for key in ["attacking", "defense", "tactics", "openings", "endgames", "positional"]}
    labels = {
        "attacking": "Attack skill",
        "defense": "Defense skill",
        "tactics": "Tactical skill",
        "openings": "Opening skill",
        "endgames": "Endgame skill",
        "positional": "Positional skill",
    }
    skill_rows = [
        {
            "key": key,
            "label": labels[key],
            "score": float(measured.get(key, defaults[key])),
            "measured": key in measured,
        }
        for key in defaults
    ]
    learning = LearningService(db).progress(user.id)
    lesson_attempts = db.scalar(
        select(func.count(LessonAttempt.id)).where(LessonAttempt.user_id == user.id)
    ) or 0
    phase = behavior.get("phase_average_cpl", {})
    best_phase = min(phase, key=phase.get) if phase else None
    worst_phase = max(phase, key=phase.get) if phase else None
    return {
        "skills": skill_rows,
        "phase_average_cpl": phase,
        "best_phase": best_phase,
        "most_common_mistake": (behavior.get("quality_counts") or {}),
        "lesson_attempts": lesson_attempts,
        "learning": learning,
        "recommendations": LearningService(db).recommendations(user),
        "note": "Skill scores are bounded heuristics derived from actual move quality; they are not Elo ratings.",
    }


@router.get("/player/behavior")
def behavior(user: User = Depends(get_current_user)):
    profile = user.profile
    return {
        "behavior": profile.behavior or {},
        "games_analyzed": (profile.behavior or {}).get("games_analyzed", 0),
        "model_type": "statistical opponent model (version 1)",
    }


@router.get("/player/learning/history")
def learning_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    models = list(
        db.scalars(select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(20))
    )
    runs = list(
        db.scalars(select(TrainingHistory).order_by(TrainingHistory.created_at.desc()).limit(20))
    )
    return {
        "models": [
            {
                "id": model.id,
                "name": model.name,
                "algorithm": model.algorithm,
                "metrics": model.metrics,
                "created_at": model.created_at.isoformat() if model.created_at else None,
                "active": model.is_active,
            }
            for model in models
        ],
        "training_runs": [
            {
                "id": run.id,
                "rows": run.dataset_rows,
                "train_rows": run.train_rows,
                "validation_rows": run.validation_rows,
                "test_rows": run.test_rows,
                "metrics": run.metrics,
                "created_at": run.created_at.isoformat() if run.created_at else None,
            }
            for run in runs
        ],
    }
