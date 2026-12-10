"""Board feature extraction shared by training and inference.

The 12 planes are piece-type/color planes, ordered white pawn..king then black
pawn..king.  No side-to-move feature is included: it is unavailable in the
supplied dataset and inferring it from the target move would leak the label.
"""
from __future__ import annotations

import numpy as np
import chess

PIECE_CODES = ("WP", "WN", "WB", "WR", "WQ", "WK", "LP", "LN", "LB", "LR", "LQ", "LK")
CODE_TO_CHANNEL = {code: index for index, code in enumerate(PIECE_CODES)}
FEATURE_COUNT = 12 * 64
MOVE_CLASSES = 64 * 64
SQUARE_INDEX = {f"{f}{r}": chess.square(
    "abcdefgh".index(f.lower()), int(r) - 1
) for r in range(1, 9) for f in "ABCDEFGH"}


def board_to_features(board: chess.Board) -> np.ndarray:
    features = np.zeros((12, 64), dtype=np.float32)
    for square, piece in board.piece_map().items():
        prefix = "W" if piece.color == chess.WHITE else "L"
        symbol = chess.piece_symbol(piece.piece_type).upper()
        channel = CODE_TO_CHANNEL.get(prefix + symbol)
        if channel is not None:
            features[channel, square] = 1.0
    return features.reshape(-1)


def dataset_row_to_features(row: dict[str, str]) -> np.ndarray:
    """Convert one CSV row (A1..H8 codes) to 12 binary planes."""
    features = np.zeros((12, 64), dtype=np.float32)
    for square in range(64):
        name = f"{'ABCDEFGH'[chess.square_file(square)]}{chess.square_rank(square) + 1}"
        code = str(row.get(name, "0")).strip().upper()
        if code in CODE_TO_CHANNEL:
            features[CODE_TO_CHANNEL[code], square] = 1.0
    return features.reshape(-1)


def encode_move(move: chess.Move) -> int:
    return 64 * move.from_square + move.to_square


def decode_move_class(class_id: int) -> tuple[int, int]:
    return divmod(int(class_id), 64)


def move_class_to_uci(class_id: int) -> str:
    from_square, to_square = decode_move_class(class_id)
    return chess.square_name(from_square) + chess.square_name(to_square)
