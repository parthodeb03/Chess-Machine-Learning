"""Command pattern: every board mutation is an undoable command."""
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
            # Restore from the pre-command move stack rather than assuming one
            # pop is enough; this keeps the command safe after redo sequences.
            target = len(self._snapshot)
            while len(self.board.move_stack) > target:
                self.board.pop()
        else:
            self.board.pop()
