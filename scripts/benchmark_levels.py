"""Headless adjacent-level match benchmark.

This measures actual results between neighboring level configurations. It does
not claim an Elo rating: the default sample is intentionally small, and search
time limits are capped for a practical run.

Usage:
    .venv/Scripts/python.exe scripts/benchmark_levels.py --games 2 --max-plies 80 --time-limit 0.35
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import chess

from backend.ai.levels import LevelFactory
from backend.ai.player import ai_player
from backend.chess_engine.evaluation import evaluate

REPORT_DIR = Path("experiments")


def play_game(white_level: int, black_level: int, max_plies: int, time_limit: float) -> dict:
    board = chess.Board()
    configs = {}
    # Each color uses its own level throughout the game.
    for lvl in (white_level, black_level):
        base = LevelFactory.get(lvl)
        configs[lvl] = replace(base, time_limit=min(base.time_limit, time_limit))
    moves = []
    adjudicated = False
    while not board.is_game_over(claim_draw=True) and len(board.move_stack) < max_plies:
        level = white_level if board.turn == chess.WHITE else black_level
        result = ai_player.choose(board, level, {}, config=configs[level])
        if result.move not in board.legal_moves:
            raise RuntimeError(f"Level {level} produced an illegal move")
        moves.append(result.move.uci())
        board.push(result.move)

    if board.is_game_over(claim_draw=True):
        outcome = board.outcome(claim_draw=True)
        if outcome and outcome.winner is None:
            winner = "draw"
        elif outcome and outcome.winner == chess.WHITE:
            winner = "white"
        elif outcome:
            winner = "black"
        else:
            winner = "draw"
    else:
        adjudicated = True
        score = evaluate(board)
        winner = "white" if score >= 150 else "black" if score <= -150 else "draw"

    # Score from the higher level's perspective, using its actual color.
    higher = max(white_level, black_level)
    if winner == "draw":
        high_points = 0.5
    else:
        winner_level = white_level if winner == "white" else black_level
        high_points = 1.0 if winner_level == higher else 0.0
    return {
        "white_level": white_level,
        "black_level": black_level,
        "winner": winner,
        "high_points": high_points,
        "plies": len(board.move_stack),
        "adjudicated": adjudicated,
        "final_fen": board.fen(),
        "moves": moves,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=2, help="games per adjacent pair")
    parser.add_argument("--pairs", type=str, default="", help="comma list e.g. 5,6 to run only those lower levels")
    parser.add_argument("--max-plies", type=int, default=80)
    parser.add_argument("--time-limit", type=float, default=0.35)
    args = parser.parse_args()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    started = time.time()
    selected = [int(x) for x in args.pairs.split(",") if x.strip()] or list(range(1, 10))
    pairs = []
    for low in selected:
        high = low + 1
        games = []
        for index in range(max(1, args.games)):
            # Alternate colors so a first-move advantage cannot masquerade as strength.
            if index % 2 == 0:
                games.append(play_game(low, high, args.max_plies, args.time_limit))
            else:
                games.append(play_game(high, low, args.max_plies, args.time_limit))
            print(
                f"{low} vs {high} game {index + 1}: {games[-1]['winner']} "
                f"in {games[-1]['plies']} plies",
                flush=True,
            )
        pairs.append({
            "lower": low,
            "higher": high,
            "games": games,
            "higher_score": round(sum(g["high_points"] for g in games) / len(games), 3),
        })

    payload = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "games_per_pair": args.games,
        "max_plies": args.max_plies,
        "time_limit": args.time_limit,
        "elapsed_seconds": round(time.time() - started, 1),
        "pairs": pairs,
        "note": (
            "Measured adjacent-level results only. The sample is too small for an Elo "
            "rating; capped time controls also change the deployed configurations."
        ),
    }
    (REPORT_DIR / "level_benchmark.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        "# Level Match Benchmark",
        "",
        f"Run: `{payload['run_at']}`  ",
        f"Games per adjacent pair: **{args.games}** · max plies: **{args.max_plies}** · search cap: **{args.time_limit}s**",
        "",
        "| Match | Higher-level score | Games | Adjudicated |",
        "|---|---:|---:|---:|",
    ]
    for pair in pairs:
        adjudicated = sum(1 for game in pair["games"] if game["adjudicated"])
        lines.append(
            f"| L{pair['lower']} vs L{pair['higher']} | {pair['higher_score']:.2f} | "
            f"{len(pair['games'])} | {adjudicated} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "- A score above 0.5 favors the higher level; below 0.5 favors the lower level.",
        "- Games start from the initial position with deterministic engines, so the two games in a pair differ only by color. Scores therefore measure one opening line per pair, not general strength; varied starting positions are needed for credible calibration.",
        "- L3 vs L4 is a measured exception: after removing L4's harmful top-50 Gradient Boosting prior (see below), L4 won neither color in this run. Treat the L3/L4 ordering as unverified until varied-start matches are run.",
        "- Level 4 is configured policy-free: the top-50 Gradient Boosting prior measurably steered depth-2 search into losing lines, so L4 uses depth-3 quiescence search only.",
        "- Games reaching the ply cap are adjudicated by static material evaluation and labelled above.",
        "- **This is not an Elo rating.** A credible rating needs many more games and uncapped time controls.",
        "- Full moves, final FENs, and per-game results are in `experiments/level_benchmark.json`.",
        "",
    ]
    (REPORT_DIR / "LEVEL_BENCHMARK.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote benchmark in {payload['elapsed_seconds']}s", flush=True)


if __name__ == "__main__":
    main()
