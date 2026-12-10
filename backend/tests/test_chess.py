from __future__ import annotations

import chess
import pytest

from backend.analytics.move_analysis import estimate_wdl, score_for_player
from backend.chess_engine.evaluation import evaluate
from backend.chess_engine.search import SearchEngine
from backend.machine_learning.features import board_to_features, encode_move


def test_evaluation_symmetry():
    board = chess.Board()
    assert evaluate(board) == 0
    board.push_san("e4")
    assert evaluate(board) != 0


def test_search_finds_mate_in_one():
    board = chess.Board("7k/5Q2/6K1/8/8/8/8/8 w - - 0 1")
    engine = SearchEngine(time_limit=1.0, node_limit=40_000, quiescence=True)
    result = engine.search(board, 2)
    assert result.move in board.legal_moves
    board.push(result.move)
    assert board.is_checkmate()


def test_search_never_returns_illegal_move():
    board = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3")
    engine = SearchEngine(time_limit=0.5, node_limit=8_000)
    result = engine.search(board, 2)
    assert result.move in board.legal_moves


def test_wdl_normalization():
    for cp in [-2000, -500, 0, 100, 700, 2500]:
        wdl = estimate_wdl(cp)
        assert set(wdl) == {"white", "draw", "black"}
        assert abs(sum(wdl.values()) - 1.0) < 0.0002
        assert all(0 <= value <= 1 for value in wdl.values())


def test_mate_wdl():
    wdl = estimate_wdl(100_000, mate=1)
    assert wdl["white"] > 0.99
    assert sum(wdl.values()) == 1.0


def test_score_for_player_conversion():
    assert score_for_player(45, chess.WHITE) == 45
    assert score_for_player(45, chess.BLACK) == -45


def test_feature_planes_and_move_encoding():
    board = chess.Board()
    features = board_to_features(board)
    assert features.shape == (768,)
    assert features.sum() == 32
    move = chess.Move.from_uci("e2e4")
    assert encode_move(move) == chess.E2 * 64 + chess.E4
    planes = features.reshape(12, 64)
    assert planes[0][chess.E2] == 1
    assert planes[6][chess.E7] == 1


def test_python_chess_rules_fixtures():
    """Rules owned by python-chess are exercised through known FEN fixtures."""
    castle = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert chess.Move.from_uci("e1g1") in castle.legal_moves
    en_passant = chess.Board("8/8/8/3pP3/8/8/8/4K2k w - d6 0 1")
    assert chess.Move.from_uci("e5d6") in en_passant.legal_moves
    promotion = chess.Board("8/P7/8/8/8/8/7k/4K3 w - - 0 1")
    assert chess.Move.from_uci("a7a8q") in promotion.legal_moves
    mate = chess.Board("7k/5Q2/6K1/8/8/8/8/8 w - - 0 1")
    mate.push_san("Qg7#")
    assert mate.is_checkmate()
    stalemate = chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
    assert stalemate.is_stalemate()
    insufficient = chess.Board("7k/8/8/8/8/8/8/4K3 w - - 0 1")
    assert insufficient.is_insufficient_material()
