"""Service layer for progression rules.

Transparent rule: a level is completed only by winning a game at that level.
A draw or loss records an attempt but does not unlock the next level.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.models.models import Game, LevelProgress, PlayerProfile
from backend.repositories.level_repository import LevelRepository


class LevelService:
    def record_game_result(self, db: Session, game: Game, player_result: str) -> None:
        levels = LevelRepository(db)
        levels.ensure_progress(game.user_id)
        progress = levels.get_progress(game.user_id, game.level)
        profile = db.query(PlayerProfile).filter(PlayerProfile.user_id == game.user_id).one()

        if progress is None:
            return
        progress.attempts += 1
        if player_result == "win":
            progress.wins += 1
            progress.status = "completed"
            progress.best_result = "win"
            progress.completed_at = progress.completed_at or datetime.now(timezone.utc)
            if game.level < 10:
                next_progress = levels.get_progress(game.user_id, game.level + 1)
                if next_progress is not None and next_progress.status == "locked":
                    next_progress.status = "available"
                    next_progress.unlocked_at = datetime.now(timezone.utc)
                    profile.highest_unlocked = max(profile.highest_unlocked, game.level + 1)
        elif player_result == "draw":
            progress.draws += 1
            progress.best_result = progress.best_result or "draw"
        else:
            progress.losses += 1
            progress.best_result = progress.best_result or "loss"

        profile.total_games += 1
        if player_result == "win":
            profile.wins += 1
        elif player_result == "draw":
            profile.draws += 1
        else:
            profile.losses += 1
        profile.current_level = profile.highest_unlocked

    @staticmethod
    def eligible(progress: LevelProgress | None) -> bool:
        return bool(progress and progress.status in {"available", "completed"})
