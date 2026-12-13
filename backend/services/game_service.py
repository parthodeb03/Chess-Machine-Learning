from __future__ import annotations

import uuid
from datetime import datetime, timezone

import chess
import chess.pgn
from sqlalchemy.orm import Session

from backend.ai.player import ai_player
from backend.analytics.move_analysis import AnalysisResult, analyze_played_move
from backend.models.models import Game, Move, MoveAnalysis, PlayerProfile, User
from backend.patterns.adapter import stockfish
from backend.patterns.command import MoveCommand
from backend.patterns.state import GameState
from backend.repositories.game_repository import GameRepository
from backend.repositories.level_repository import LevelRepository
from backend.services.level_service import LevelService
from backend.services.profile_service import profile_service


class GameError(Exception):
    status_code = 400


class GameNotFound(GameError):
    status_code = 404


class IllegalMove(GameError):
    status_code = 422


class GameFinished(GameError):
    status_code = 409


class LevelLocked(GameError):
    status_code = 403


class GameService:
    def __init__(self, db: Session):
        self.db = db
        self.games = GameRepository(db)
        self.levels = LevelRepository(db)

    def create_game(self, user: User, level: int, player_color: str = "white") -> Game:
        if level < 1 or level > 10:
            raise GameError("Level must be between 1 and 10")
        if player_color not in ("white", "black"):
            raise GameError("Player color must be white or black")
        self.levels.ensure_progress(user.id)
        if not self.levels.is_unlocked(user.id, level):
            raise LevelLocked("Complete the previous level to unlock this one")
        game = Game(
            id=str(uuid.uuid4()),
            user_id=user.id,
            level=level,
            player_color=player_color,
            status="in_progress",
            fen=chess.Board().fen(),
            pgn="",
            white_ms=0,
            black_ms=0,
        )
        self.games.create(game)
        self.db.commit()
        self.db.refresh(game)
        if player_color == "black":
            board = chess.Board()
            profile = self.db.query(PlayerProfile).filter(PlayerProfile.user_id == user.id).one()
            ai_result = ai_player.choose(board, level, profile.behavior or {})
            if ai_result.move in board.legal_moves:
                game.ai_thinking_ms = ai_result.thinking_ms
                self._play_and_record(game, board, ai_result.move, is_player_move=False)
                game.fen = board.fen()
                game.pgn = self._pgn(board)
                self.db.commit()
                self.db.refresh(game)
        return game

    def get_game(self, user: User, game_id: str) -> Game:
        game = self.games.get(game_id, user.id)
        if game is None:
            raise GameNotFound("Game not found")
        return game

    def state(self, game: Game) -> dict:
        board = self._board_from_moves(game)
        moves = []
        for move in sorted(game.moves, key=lambda m: m.ply):
            analysis = move.analysis
            moves.append({
                "ply": move.ply,
                "move_number": move.move_number,
                "side": move.side,
                "san": move.san,
                "uci": move.uci,
                "is_player_move": move.is_player_move,
                "quality": move.quality,
                "cp_loss": move.cp_loss,
                "eval_cp": move.eval_cp,
                "analysis": self._analysis_dict(analysis),
            })
        legal = []
        for move in board.legal_moves:
            legal.append({
                "uci": move.uci(),
                "san": board.san(move),
                "from": chess.square_name(move.from_square),
                "to": chess.square_name(move.to_square),
                "promotion": chess.piece_symbol(move.promotion) if move.promotion else None,
            })
        outcome = board.outcome(claim_draw=True)
        termination = outcome.termination.name.lower().replace("_", " ") if outcome and outcome.termination else None
        return {
            "id": game.id,
            "level": game.level,
            "source": game.source,
            "player_color": game.player_color,
            "status": game.status,
            "result": game.result,
            "fen": board.fen(),
            "turn": "white" if board.turn == chess.WHITE else "black",
            "in_check": board.is_check(),
            "is_game_over": outcome is not None or game.status != "in_progress",
            "termination": termination,
            "legal_moves": legal,
            "moves": moves,
            "pgn": game.pgn,
            "ai_thinking_ms": game.ai_thinking_ms,
            "white_ms": game.white_ms or 0,
            "black_ms": game.black_ms or 0,
            "can_undo": game.status == "in_progress" and bool(game.moves),
            "can_redo": game.status == "in_progress" and bool(game.redo_stack),
            "stockfish_available": stockfish.available,
            "eval_history": [
                {
                    "ply": m["ply"],
                    "eval_cp": m["eval_cp"],
                    "wdl": (m["analysis"] or {}).get("wdl", {}),
                    "quality": m["quality"],
                }
                for m in moves
            ],
            "started_at": game.started_at.isoformat() if game.started_at else None,
            "completed_at": game.completed_at.isoformat() if game.completed_at else None,
        }

    def play_player_move(self, user: User, game_id: str, uci: str, promotion: str | None = None) -> dict:
        game = self.get_game(user, game_id)
        if game.status != "in_progress":
            raise GameFinished("This game is finished")
        board = self._board_from_moves(game)
        player_turn = chess.WHITE if game.player_color == "white" else chess.BLACK
        if board.turn != player_turn:
            raise IllegalMove("It is not the player's turn")
        try:
            move = chess.Move.from_uci(uci)
        except ValueError as exc:
            raise IllegalMove("Invalid UCI move") from exc
        if promotion and not move.promotion:
            try:
                move = chess.Move(move.from_square, move.to_square, chess.Piece.from_symbol(promotion).piece_type)
            except ValueError as exc:
                raise IllegalMove("Invalid promotion piece") from exc
        if move not in board.legal_moves:
            raise IllegalMove("That move is not legal in the current position")

        self._play_and_record(game, board, move, is_player_move=True)
        game.redo_stack = []
        if not self._finish_if_over(game, board):
            self.db.flush()
            profile = self.db.query(PlayerProfile).filter(PlayerProfile.user_id == user.id).one()
            ai_result = ai_player.choose(board, game.level, profile.behavior or {})
            if ai_result.move not in board.legal_moves:
                raise IllegalMove("AI produced an illegal move; the move was rejected")
            game.ai_thinking_ms = ai_result.thinking_ms
            self._play_and_record(game, board, ai_result.move, is_player_move=False)
            self._finish_if_over(game, board)

        game.fen = board.fen()
        game.pgn = self._pgn(board)
        self.db.commit()
        return self.state(game)

    def undo(self, user: User, game_id: str) -> dict:
        game = self.get_game(user, game_id)
        if game.status != "in_progress":
            raise GameFinished("Finished games cannot be undone")
        if not game.moves:
            raise GameError("There are no moves to undo")
        moves = sorted(game.moves, key=lambda m: m.ply)
        removed: list[Move] = []

        if moves and not moves[-1].is_player_move:
            removed.insert(0, moves.pop())
        if moves and moves[-1].is_player_move:
            removed.insert(0, moves.pop())
        elif moves and not moves[-1].is_player_move and len(moves) > 1:
            removed.insert(0, moves.pop())
            if moves and moves[-1].is_player_move:
                removed.insert(0, moves.pop())
        if not removed:
            removed.insert(0, moves.pop())

        uci_sequence = [m.uci for m in removed]
        for move in reversed(removed):
            self.db.delete(move)
        self.db.flush()
        self.db.refresh(game)
        board = self._board_from_moves(game)
        game.fen = board.fen()
        game.pgn = self._pgn(board)
        stack = list(game.redo_stack or [])
        stack.append(uci_sequence)
        game.redo_stack = stack
        self.db.commit()
        return self.state(game)

    def redo(self, user: User, game_id: str) -> dict:
        game = self.get_game(user, game_id)
        if game.status != "in_progress":
            raise GameFinished("Finished games cannot be redone")
        stack = list(game.redo_stack or [])
        if not stack:
            raise GameError("There are no moves to redo")
        sequence = stack.pop()
        game.redo_stack = stack
        board = self._board_from_moves(game)
        for index, uci in enumerate(sequence):
            try:
                move = chess.Move.from_uci(uci)
            except ValueError:
                break
            if move not in board.legal_moves:
                break
            player_turn = chess.WHITE if game.player_color == "white" else chess.BLACK
            is_player = board.turn == player_turn
            self._play_and_record(game, board, move, is_player_move=is_player)
            if self._finish_if_over(game, board):
                break
        game.fen = board.fen()
        game.pgn = self._pgn(board)
        self.db.commit()
        return self.state(game)

    def resign(self, user: User, game_id: str) -> dict:
        game = self.get_game(user, game_id)
        if game.status != "in_progress":
            raise GameFinished("This game is finished")
        result = "black_win" if game.player_color == "white" else "white_win"
        state = GameState(game.status).transition(result)
        game.status = state.name
        game.result = result
        game.completed_at = datetime.now(timezone.utc)
        game.pgn = self._pgn(self._board_from_moves(game))
        LevelService().record_game_result(self.db, game, "loss")
        profile_service.update_after_game(self.db, game)
        self.db.commit()
        self.db.refresh(game)
        return self.state(game)

    def restart(self, user: User, game_id: str) -> dict:
        game = self.get_game(user, game_id)
        if game.status == "in_progress":
            game.status = GameState(game.status).transition("abandoned").name
            game.pgn = game.pgn or self._pgn(self._board_from_moves(game))
            self.db.commit()
        new_game = self.create_game(user, game.level, game.player_color)
        return self.state(new_game)

    def _play_and_record(
        self,
        game: Game,
        board: chess.Board,
        move: chess.Move,
        is_player_move: bool,
        analysis_depth: int = 2,
        analysis_time: float = 0.45,
        analysis_nodes: int = 22_000,
    ) -> None:
        fen_before = board.fen()
        side = "white" if board.turn == chess.WHITE else "black"
        move_number = board.fullmove_number
        san = board.san(move)
        try:
            analysis = analyze_played_move(
                board, move, depth=analysis_depth,
                time_limit=analysis_time, node_limit=analysis_nodes,
            )
        except Exception:
            analysis = AnalysisResult(
                best_uci=None,
                best_eval_cp=None,
                played_eval_cp=None,
                centipawn_loss=0,
                quality="Unclassified",
                tactical_tags=[],
                wdl={},
                explanation="Analysis was unavailable for this move.",
            )

        command = MoveCommand(board, move)
        command.execute()
        ply = len(game.moves) + 1
        record = Move(
            game_id=game.id,
            ply=ply,
            move_number=move_number,
            side=side,
            san=san,
            uci=move.uci(),
            fen_before=fen_before,
            fen_after=board.fen(),
            is_player_move=is_player_move,
            quality=analysis.quality,
            cp_loss=analysis.centipawn_loss,
            eval_cp=(
                analysis.played_eval_cp
                if analysis.played_eval_cp is None or side == "white"
                else -analysis.played_eval_cp
            ),
        )
        record.analysis = MoveAnalysis(
            best_uci=analysis.best_uci,
            best_eval_cp=analysis.best_eval_cp,
            played_eval_cp=analysis.played_eval_cp,
            centipawn_loss=analysis.centipawn_loss,
            quality=analysis.quality,
            tactical_tags=analysis.tactical_tags,
            wdl=analysis.wdl,
            explanation=analysis.explanation,
        )
        self.db.add(record)
        game.moves.append(record)
        game.fen = board.fen()
        game.pgn = self._pgn(board)

    def _finish_if_over(self, game: Game, board: chess.Board) -> bool:
        state = GameState(game.status)
        if state.name != "in_progress":
            return True
        outcome = board.outcome(claim_draw=True)
        if outcome is None:
            return False
        if outcome.winner is None:
            result = "draw"
        elif outcome.winner == chess.WHITE:
            result = "white_win"
        else:
            result = "black_win"
        state = state.transition(result)
        game.status = state.name
        game.result = result
        game.completed_at = datetime.now(timezone.utc)
        game.pgn = self._pgn(board)
        player_result = self._player_result(game, result)
        LevelService().record_game_result(self.db, game, player_result)
        profile_service.update_after_game(self.db, game)
        return True

    def _player_result(self, game: Game, result: str) -> str:
        if result == "draw":
            return "draw"
        winner_color = "white" if result == "white_win" else "black"
        return "win" if winner_color == game.player_color else "loss"

    def _board_from_moves(self, game: Game) -> chess.Board:
        board = chess.Board()
        for move in sorted(game.moves, key=lambda m: m.ply):
            try:
                parsed = chess.Move.from_uci(move.uci)
            except ValueError as exc:
                raise GameError("Stored game contains an invalid move") from exc
            if parsed not in board.legal_moves:
                raise GameError("Stored game contains an illegal move sequence")
            board.push(parsed)
        return board

    @staticmethod
    def _pgn(board: chess.Board) -> str:
        if not board.move_stack:
            return ""
        game = chess.pgn.Game.from_board(board)
        game.headers["Event"] = "Adaptive Chess Intelligence Platform"
        game.headers["Site"] = "Local"
        game.headers["Result"] = board.result(claim_draw=True) if board.is_game_over(claim_draw=True) else "*"
        return str(game)

    @staticmethod
    def _analysis_dict(analysis: MoveAnalysis | None) -> dict | None:
        if analysis is None:
            return None
        return {
            "best_uci": analysis.best_uci,
            "best_eval_cp": analysis.best_eval_cp,
            "played_eval_cp": analysis.played_eval_cp,
            "centipawn_loss": analysis.centipawn_loss,
            "quality": analysis.quality,
            "tactical_tags": analysis.tactical_tags,
            "wdl": analysis.wdl,
            "explanation": analysis.explanation,
        }
