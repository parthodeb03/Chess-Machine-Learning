# Level Match Benchmark

Run: `2026-12-10T11:45:08.393036+00:00`  
Games per adjacent pair: **2** · max plies: **80** · search cap: **0.35s**

| Match | Higher-level score | Games | Adjudicated |
|---|---:|---:|---:|
| L1 vs L2 | 1.00 | 2 | 2 |
| L2 vs L3 | 1.00 | 2 | 0 |
| L3 vs L4 | 0.00 | 2 | 1 |
| L4 vs L5 | 0.50 | 2 | 2 |
| L5 vs L6 | 0.50 | 2 | 1 |
| L6 vs L7 | 0.50 | 2 | 1 |
| L7 vs L8 | 0.50 | 2 | 1 |
| L8 vs L9 | 1.00 | 2 | 0 |
| L9 vs L10 | 1.00 | 2 | 0 |

## Interpretation

- A score above 0.5 favors the higher level; below 0.5 favors the lower level.
- Games start from the initial position with deterministic engines, so the two games in a pair differ only by color. Scores therefore measure one opening line per pair, not general strength; varied starting positions are needed for credible calibration.
- L3 vs L4 is a measured exception: after removing L4's harmful top-50 Gradient Boosting prior, L4 (depth-3 quiescence, policy-free) still won neither color in this run. Treat the L3/L4 ordering as unverified until varied-start matches are run.
- Level 4 is configured policy-free: the top-50 Gradient Boosting prior measurably steered depth-2 search into losing lines, so L4 uses depth-3 quiescence search only.
- Games reaching the ply cap are adjudicated by static material evaluation and labelled above.
- **This is not an Elo rating.** A credible rating needs many more games and uncapped time controls.
- Full moves, final FENs, and per-game results are in `experiments/level_benchmark.json`.
