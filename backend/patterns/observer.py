"""Observer pattern used to decouple completed-game analytics from gameplay."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass
class GameCompletedEvent:
    user_id: int
    game_id: str
    result: str
    player_color: str


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[type, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_type: type, handler: Callable[[Any], None]) -> None:
        self._subscribers[event_type].append(handler)

    def publish(self, event: Any) -> None:
        for handler in self._subscribers[type(event)]:
            handler(event)


event_bus = EventBus()
