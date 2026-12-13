from __future__ import annotations

from dataclasses import dataclass, field

import chess


@dataclass
class MoveCommand:
    board: chess.Board
    move: chess.Move
    _snapshot: list[chess.Move] = field(default_factory=list)

    def execute(self) -> chess.Move:
        if self.move not in self.board.legal_moves:
            raise ValueError(f"Illegal move: {self.move.uci()}")
        self._snapshot = list(self.board.move_stack)
        self.board.push(self.move)
        return self.move

    def undo(self) -> None:
        if not self.board.move_stack:
            return
        if self._snapshot:


            target = len(self._snapshot)
            while len(self.board.move_stack) > target:
                self.board.pop()
        else:
            self.board.pop()
