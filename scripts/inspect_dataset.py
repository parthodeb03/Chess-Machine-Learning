"""Full, reproducible audit of CHESS_DATA.csv.

Run with: .venv/Scripts/python.exe scripts/inspect_dataset.py
Outputs dataset/reports/dataset_audit.json and DATASET_AUDIT.md.
"""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

CSV = Path("CHESS_DATA.csv")
OUT = Path("dataset/reports")
OUT.mkdir(parents=True, exist_ok=True)
VALID_PIECES = {
    "0", "WR", "WN", "WB", "WQ", "WK", "WP",
    "LR", "LN", "LB", "LQ", "LK", "LP",
}
VALID_SQUARES = {f"{f}{r}" for f in "ABCDEFGH" for r in "12345678"}

t0 = time.time()
piece_counts: Counter[str] = Counter()
null_cells = 0
invalid_cells = 0
invalid_examples: list[str] = []
rows = 0
chunks = 0
bad_from = 0
bad_to = 0
same_from_to = 0
promotion_targets = 0
origin_empty = 0
origin_piece_counts: Counter[str] = Counter()
dest_piece_counts: Counter[str] = Counter()
wk_counts: Counter[int] = Counter()
lk_counts: Counter[int] = Counter()
from_counts: Counter[str] = Counter()
to_counts: Counter[str] = Counter()
side_hint_counts: Counter[str] = Counter()
color_switches = 0
color_no_switch = 0
prev_side: str | None = None
board_hashes: list[np.ndarray] = []
row_hashes: list[np.ndarray] = []
first_rows: list[dict] = []
last_rows: list[dict] = []

for chunk in pd.read_csv(
    CSV, dtype=str, keep_default_na=False, chunksize=250_000,
    on_bad_lines="warn",
):
    chunks += 1
    board_cols = list(chunk.columns[:64])
    moves = chunk.iloc[:, 64:66]
    n = len(chunk)
    rows += n
    if not first_rows:
        first_rows = chunk.head(3).to_dict("records")
    last_rows = chunk.tail(3).to_dict("records")

    board = chunk[board_cols].to_numpy(dtype=object)
    flat = board.ravel()
    values, counts = np.unique(flat, return_counts=True)
    piece_counts.update(dict(zip(values.tolist(), counts.tolist())))
    null_cells += int(np.sum(flat == ""))
    invalid_mask = ~np.isin(flat, list(VALID_PIECES))
    invalid_cells += int(invalid_mask.sum())
    if invalid_mask.any() and len(invalid_examples) < 10:
        invalid_examples.extend(flat[invalid_mask][:10].tolist())

    wk_counts.update({
        int(k): int(v) for k, v in zip(*np.unique(np.sum(board == "WK", axis=1), return_counts=True))
    })
    lk_counts.update({
        int(k): int(v) for k, v in zip(*np.unique(np.sum(board == "LK", axis=1), return_counts=True))
    })

    mf = moves.iloc[:, 0].to_numpy(dtype=object)
    mt = moves.iloc[:, 1].to_numpy(dtype=object)
    bad_from += int((~np.isin(mf, list(VALID_SQUARES))).sum())
    bad_to += int((~np.isin(mt, list(VALID_SQUARES))).sum())
    same_from_to += int((mf == mt).sum())
    promotion_targets += int(pd.Series(mt).str.endswith(("1", "8")).sum())
    from_counts.update(pd.Series(mf).value_counts().to_dict())
    to_counts.update(pd.Series(mt).value_counts().to_dict())

    square_index = {name: i for i, name in enumerate(board_cols)}
    idx = np.array([square_index.get(str(s), -1) for s in mf], dtype=np.int64)
    valid_idx = idx >= 0
    origin_values = np.full(n, "", dtype=object)
    origin_values[valid_idx] = board[np.arange(n)[valid_idx], idx[valid_idx]]
    origin_empty += int((origin_values == "0").sum())
    origin_piece_counts.update(pd.Series(origin_values).value_counts().to_dict())

    idx_to = np.array([square_index.get(str(s), -1) for s in mt], dtype=np.int64)
    valid_to = idx_to >= 0
    dest_values = np.full(n, "", dtype=object)
    dest_values[valid_to] = board[np.arange(n)[valid_to], idx_to[valid_to]]
    dest_piece_counts.update(pd.Series(dest_values).value_counts().to_dict())

    sides = np.where(
        np.char.startswith(origin_values.astype(str), "W"), "W",
        np.where(np.char.startswith(origin_values.astype(str), "L"), "L", "?"),
    )
    side_hint_counts.update(pd.Series(sides).value_counts().to_dict())
    if prev_side is not None and len(sides):
        compare = np.concatenate(([prev_side], sides[:-1]))
        known = (sides != "?") & (compare != "?")
        color_switches += int(((sides != compare) & known).sum())
        color_no_switch += int(((sides == compare) & known).sum())
    prev_side = str(sides[-1]) if len(sides) else prev_side

    board_hashes.append(
        pd.util.hash_pandas_object(chunk[board_cols], index=False).to_numpy(dtype=np.uint64)
    )
    row_hashes.append(
        pd.util.hash_pandas_object(chunk, index=False).to_numpy(dtype=np.uint64)
    )
    print(f"chunk {chunks}: {rows:,} rows, {time.time() - t0:.1f}s", flush=True)

print("combining hash arrays", flush=True)
bh = np.concatenate(board_hashes) if board_hashes else np.array([], dtype=np.uint64)
rh = np.concatenate(row_hashes) if row_hashes else np.array([], dtype=np.uint64)
del board_hashes, row_hashes
unique_boards, board_multiplicity = np.unique(bh, return_counts=True)
unique_position_count = int(len(unique_boards))
unique_rows = int(np.unique(rh).size)
del bh, rh
repeated_position_rows = int(rows - unique_position_count)
max_multiplicity = int(board_multiplicity.max()) if len(board_multiplicity) else 0
multiplicity_hist = {
    str(int(k)): int(v)
    for k, v in zip(*np.unique(board_multiplicity, return_counts=True))
}
del unique_boards, board_multiplicity

report = {
    "dataset": str(CSV),
    "file_size_bytes": CSV.stat().st_size,
    "rows": rows,
    "columns": 66,
    "column_names": list(pd.read_csv(CSV, nrows=0).columns),
    "all_square_columns": [f"{f}{r}" for r in range(1, 9) for f in "ABCDEFGH"],
    "dtypes": {
        "raw_naive": "Mixed string/int64 because empty squares are 0",
        "normalized_ingestion": "Every square and move column read as string; '0' = empty square",
    },
    "null_cells": null_cells,
    "invalid_piece_cells": invalid_cells,
    "invalid_piece_examples": invalid_examples,
    "piece_value_counts": dict(piece_counts.most_common()),
    "king_count_distribution": {"WK": dict(wk_counts), "LK": dict(lk_counts)},
    "move_columns": {
        "invalid_from_values": bad_from,
        "invalid_to_values": bad_to,
        "same_square_moves": same_from_to,
        "targets_on_rank_1_or_8": promotion_targets,
        "origin_empty": origin_empty,
    },
    "origin_piece_counts": dict(origin_piece_counts.most_common()),
    "destination_occupancy_before_move": dict(dest_piece_counts.most_common()),
    "target_derived_side_label_counts": dict(side_hint_counts),
    "consecutive_same_colour_move_rows": color_no_switch,
    "consecutive_colour_switches": color_switches,
    "move_from_counts": from_counts.most_common(),
    "move_to_counts": to_counts.most_common(),
    "duplicates": {
        "exact_duplicate_rows_by_hash": int(rows - unique_rows),
        "unique_board_positions_by_hash": unique_position_count,
        "rows_in_repeated_positions": repeated_position_rows,
        "max_position_multiplicity": max_multiplicity,
        "multiplicity_histogram": multiplicity_hist,
        "hash_collision_note": "64-bit hashes; collision probability is negligible but not zero.",
    },
    "first_rows": first_rows,
    "last_rows": last_rows,
    "elapsed_seconds": round(time.time() - t0, 2),
    "limitations": [
        "No game IDs, result labels, side-to-move, castling rights, en-passant target, halfmove clock, or fullmove number.",
        "A from/to pair does not encode promotion choice.",
        "Rows are not guaranteed to be grouped into independently sampled games.",
        "Positions repeat; random row splits leak positions or near-identical positions into test data.",
        "No outcome label exists, so win/draw/loss probabilities cannot be supervised from this file.",
        "Side-to-move can be inferred from the moved piece only by peeking at the target label; that must not become an input feature.",
    ],
}
(OUT / "dataset_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
summary = [
    "# CHESS_DATA.csv Audit", "",
    f"- Rows: **{rows:,}**",
    "- Columns: **66** (64 board squares + `MOVE_FROM` + `MOVE_TO`)",
    f"- File size: **{CSV.stat().st_size / 1e6:.1f} MB**",
    f"- Empty cells: **{null_cells:,}**",
    f"- Invalid piece cells: **{invalid_cells:,}**",
    f"- Invalid `MOVE_FROM`: **{bad_from:,}**; invalid `MOVE_TO`: **{bad_to:,}**; same-square: **{same_from_to:,}**",
    f"- Moves from an empty origin: **{origin_empty:,}**",
    f"- Promotion candidates by destination rank alone: **{promotion_targets:,}**",
    f"- Exact duplicate rows (hash estimate): **{rows - unique_rows:,}**",
    f"- Unique board-position hashes: **{unique_position_count:,}**",
    f"- Rows in repeated positions: **{repeated_position_rows:,}**; max multiplicity: **{max_multiplicity:,}**",
    f"- Consecutive same-colour move rows: **{color_no_switch:,}**; switches: **{color_switches:,}**",
    f"- Audit runtime: **{time.time() - t0:.1f}s**", "",
    "Full details: `dataset/reports/dataset_audit.json`.", "",
]
(OUT / "DATASET_AUDIT.md").write_text("\n".join(summary), encoding="utf-8")
print(json.dumps({
    "rows": rows,
    "invalid_piece_cells": invalid_cells,
    "null_cells": null_cells,
    "duplicates": report["duplicates"],
    "move_columns": report["move_columns"],
}, indent=2))
print(f"Wrote {OUT / 'dataset_audit.json'} in {time.time() - t0:.1f}s")
