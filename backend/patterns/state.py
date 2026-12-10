"""State pattern for game lifecycle transitions.

The database stores the state name. The transition table is authoritative and
prevents a completed game from being silently reactivated by an API request.
"""
from __future__ import annotations

from dataclasses import dataclass


TERMINAL_STATES = {"white_win", "black_win", "draw", "abandoned"}


@dataclass(frozen=True)
class GameState:
    name: str

    def can_transition_to(self, target: str) -> bool:
        if self.name == "in_progress":
            return target in {"in_progress"} | TERMINAL_STATES
        if self.name in TERMINAL_STATES:
            return target == self.name
        return False

    def transition(self, target: str) -> "GameState":
        if not self.can_transition_to(target):
            raise ValueError(f"Invalid game state transition: {self.name} -> {target}")
        return GameState(target)


def result_to_state(result: str | None, player_color: str) -> str:
    if result is None:
        return "in_progress"
    if result == "draw":
        return "draw"
    if result == "1-0":
        return "white_win"
    if result == "0-1":
        return "black_win"
    raise ValueError(f"Unknown result: {result}")
