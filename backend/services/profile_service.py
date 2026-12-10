"""Personalized player model built from completed games.

This is a transparent statistical opponent model, not a neural network claiming
abilities it does not have.  It records real move qualities, phases, opening
patterns, and tactical tags, then derives bounded skill estimates.  Future
neural personalization can replace the estimator behind the same interface.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

import chess
from sqlalchemy.orm import Session

from backend.chess_engine.evaluation import PIECE_VALUES
from backend.models.models import Game, PlayerProfile


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, round(value, 1)))


class ProfileService:
    def update_after_game(self, db: Session, game: Game) -> None:
        profile = db.query(PlayerProfile).filter(PlayerProfile.user_id == game.user_id).one()
        behavior = dict(profile.behavior or {})
        board = chess.Board()
        opening_moves: list[str] = []
        phase_cpl: dict[str, list[int]] = {"opening": [], "middlegame": [], "endgame": []}
        tag_counts: Counter[str] = Counter()
        quality_counts: Counter[str] = Counter()
        check_losses: list[int] = []
        aggressive_moves = 0
        player_moves = 0

        for move in game.moves:
            if not move.is_player_move:
                if move.uci:
                    try:
                        board.push_uci(move.uci)
                    except ValueError:
                        break
                continue
            player_moves += 1
            cpl = move.cp_loss or 0
            quality_counts[move.quality or "Unclassified"] += 1
            if move.analysis:
                tag_counts.update(move.analysis.tactical_tags or [])
            phase = self._phase(board)
            phase_cpl[phase].append(cpl)
            if board.is_check():
                check_losses.append(cpl)
            if move.san.endswith("+") or move.san.endswith("#") or "x" in move.san:
                aggressive_moves += 1
            if board.fullmove_number <= 10:
                opening_moves.append(move.san)
            try:
                board.push_uci(move.uci)
            except ValueError:
                break

        analyzed = sum(quality_counts.values())
        avg_cpl = (
            round(sum(c for values in phase_cpl.values() for c in values) / analyzed, 1)
            if analyzed else 0.0
        )
        blunder_rate = (
            (quality_counts["Blunder"] + quality_counts["Blind Spot"]) / analyzed
            if analyzed else 0.0
        )
        mistake_rate = (
            (quality_counts["Mistake"] + quality_counts["Inaccuracy"]) / analyzed
            if analyzed else 0.0
        )
        opening_avg = self._avg(phase_cpl["opening"])
        endgame_avg = self._avg(phase_cpl["endgame"])
        defense_avg = self._avg(check_losses) if check_losses else avg_cpl

        # Bounded, documented heuristics derived from measured move data.
        skills = {
            "attacking": _clamp(100 - avg_cpl / 12 + aggressive_moves * 1.5),
            "defense": _clamp(100 - defense_avg / 10),
            "tactics": _clamp(100 - blunder_rate * 100 - mistake_rate * 25),
            "openings": _clamp(100 - opening_avg / 8),
            "endgames": _clamp(100 - endgame_avg / 8),
            "positional": _clamp(100 - avg_cpl / 10),
        }

        previous_games = int(behavior.get("games_analyzed", 0))
        history = list(behavior.get("opening_moves", []))
        history.extend(opening_moves)
        behavior.update({
            "games_analyzed": previous_games + 1,
            "avg_centipawn_loss": avg_cpl,
            "blunder_rate": round(blunder_rate * 100, 1),
            "mistake_rate": round(mistake_rate * 100, 1),
            "quality_counts": dict(quality_counts),
            "tactical_tag_counts": dict(tag_counts),
            "opening_moves": history[-100:],
            "phase_average_cpl": {
                phase: round(self._avg(values), 1)
                for phase, values in phase_cpl.items()
            },
            "skills": skills,
            "style": {
                "aggression": _clamp(aggressive_moves / max(1, player_moves) * 100),
                "avg_cpl": avg_cpl,
            },
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        profile.behavior = behavior
        profile.updated_at = datetime.now(timezone.utc)

    @staticmethod
    def _avg(values: list[int]) -> float:
        return sum(values) / len(values) if values else 0.0

    @staticmethod
    def _phase(board: chess.Board) -> str:
        if board.fullmove_number <= 10:
            return "opening"
        material = sum(
            PIECE_VALUES[piece.piece_type]
            for piece in board.piece_map().values()
            if piece.piece_type != chess.KING
        )
        return "endgame" if material < 2200 else "middlegame"


profile_service = ProfileService()
