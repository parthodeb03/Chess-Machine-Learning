# Development Roadmap & Phase Checklist

This project was developed in controlled phases. This file records what is actually
implemented, what is verified, and what remains. A checked item must correspond to
working code and a successful check.

## Phase 1 — Foundation ✅
- [x] Inspect the supplied dataset directly (2,632,753 rows, 66 columns).
- [x] Document schema, value encoding, missing data, duplicates, repeated positions, and limitations.
- [x] Create frontend/backend separation and package structure.
- [x] Configure FastAPI, SQLAlchemy, environment variables, CORS, JWT auth, bcrypt.
- [x] Create normalized database models and Alembic initial migration.
- [x] Seed 10 levels, 6 lesson categories, 12 validated lessons.
- [x] Serve frontend from FastAPI and provide API docs.

## Phase 2 — Chess gameplay ✅
- [x] Python-Chess authoritative rules.
- [x] Legal move validation on every submitted move.
- [x] Check, checkmate, stalemate, draw rules, castling, en passant, promotion.
- [x] Turn management, AI reply, move history, PGN export.
- [x] Strict mainline PGN import with review-only storage and grading.
- [x] Persistence and resumption.
- [x] Undo/redo complete turns and restart.
- [x] Browser board with legal highlights, captures, promotion picker, check highlight.
- [x] Captured pieces, move list, evaluation bar, player/AI indicators.

## Phase 3 — Machine learning ✅ (baseline, limited data)
- [x] Full dataset audit.
- [x] Streaming deterministic sampling.
- [x] 12-plane feature encoding.
- [x] 4096-class from/to target with promotion exclusion.
- [x] Grouped train/validation/test split.
- [x] Decision Tree, Logistic Regression, Random Forest, Histogram Gradient Boosting, MLP.
- [x] Top-1/3/5, macro F1, latency, model size.
- [x] Saved joblib models + metadata + DB model registry.
- [x] Lazy inference cache plus background warm-up; no startup training.
- [x] Gradient boosting constrained to top-50 classes for playable latency.
- [ ] Full 2.63M-row training and broader hyperparameter study.
- [x] PyTorch policy network trained and integrated at Levels 7–8.
- [ ] PyTorch value network.
- [ ] Calibrated WDL/outcome model (requires outcome-labelled data).

## Phase 4 — Ten-level AI ✅ (calibration pending)
- [x] Factory-configured ten levels.
- [x] Minimax, alpha-beta, move ordering, quiescence.
- [x] Positional evaluation.
- [x] ML policy integration for levels 1–5 when models exist.
- [x] Adaptive level 9 bias from measured weaknesses.
- [x] Stockfish 17.1 UCI adapter and Level 10 integration.
- [x] Deep alpha-beta fallback when Stockfish is absent.
- [x] Controlled level randomness.
- [ ] Controlled match calibration and measured Elo-style strength report.
- [ ] Verify strength monotonicity across all ten levels through repeated games.

## Phase 5 — Personalization ✅ (statistical v1)
- [x] Persist complete games and moves.
- [x] Replay moves for behavioral analysis.
- [x] Opening preferences, CPL, blunder rate, tactical tags, phase stats.
- [x] Bounded skill estimates for six areas.
- [x] Recommendations from measured weaknesses.
- [x] Profile survives level progression.
- [ ] Neural personalized model.
- [ ] Controlled incremental learning with rollback and catastrophic-forgetting tests.
- [ ] Adaptation A/B experiment with statistical significance.

## Phase 6 — Move analysis ✅
- [x] Analyze every human and AI move.
- [x] Centipawn loss with mate handling.
- [x] Primary quality classification.
- [x] Brilliant/Great conservative heuristics.
- [x] Missed Win and Blind Spot labels.
- [x] Tactical tags independent from primary quality.
- [x] WDL estimate normalized to 1.0.
- [x] Evaluation history and per-move explanations.
- [ ] Calibrate classification thresholds against a large labelled benchmark.
- [ ] Stockfish-based MultiPV analysis for stronger Great/Brilliant criteria.

## Phase 7 — Learning Academy ✅ (initial library)
- [x] Six categories with DB counts.
- [x] Twelve lessons with objectives, concept, FEN, demo, exercise, solution, alternatives.
- [x] Seed-time legality validation for SAN and UCI lines.
- [x] Server-side attempt validation and persistence.
- [x] Interactive board and step-through demonstration.
- [x] Category filters and difficulty filters.
- [x] Lesson recommendations.
- [x] Skill progress per category.
- [ ] Expand lesson library substantially.
- [ ] Add spaced repetition and richer exercise types (multiple moves, choose-the-plan).
- [ ] Automated content-quality checks against Stockfish.

## Phase 8 — Analytics and patterns ✅ (initial)
- [x] Dashboard, progress, profile, per-game review.
- [x] Real game/move/lesson data only.
- [x] Strategy, Factory, Command, State, Adapter, Repository, Service Layer.
- [x] Observer for frontend preference propagation.
- [x] ER/UML/sequence/data-flow documentation.
- [ ] WebSocket live updates.
- [x] Chrome browser smoke suite for dashboard, gameplay, PGN import, and lessons.
- [x] PGN mainline import with strict validation and review-only storage.
- [ ] PostgreSQL CI verification.

## Phase 9 — Finalization 🚧
- [x] Backend pytest suite (24 passing).
- [x] JavaScript syntax checks.
- [x] Chrome browser smoke suite.
- [x] Headless adjacent-level match benchmark (small sample; not Elo).
- [x] Dataset audit report.
- [x] Model comparison report.
- [x] README with exact setup/run/test commands.
- [ ] Full browser E2E tests.
- [ ] Statistically credible level calibration and all five academic experiments.
- [ ] Deployment hardening and production PostgreSQL run.

---

## Next recommended milestones

### Milestone 2 — Strength calibration
1. [x] Headless match runner between every adjacent level (`scripts/benchmark_levels.py`).
2. Add varied starting positions (the current run uses one deterministic line per pair, so L3 vs L4 ordering remains unverified).
3. Report win/draw/loss with confidence intervals and search nodes.
4. Tune depth/time/randomness so level strength is monotonic.
5. Document Level 10 behavior with and without Stockfish.

### Milestone 3 — Stronger policy and value
1. Add side-to-move, castling, en passant, and promotion context from a richer PGN source.
2. Train a PyTorch value network on outcome-labelled games.
3. Compare against the current baselines with leakage-aware game-level splits.
4. Keep python-chess as legality gate; never let the model choose illegal moves.
5. Replace the WDL heuristic only after calibration on outcome data.

### Milestone 4 — Real-time and scale
1. Add WebSocket game sessions with authoritative server events.
2. Move long analyses/training to a task queue.
3. Add PostgreSQL integration tests and production migration workflow.
4. Add structured logging, request IDs, rate limits, and cancellation for analysis.

### Milestone 5 — Learning science
1. Expand the academy and add adaptive spaced repetition.
2. Run lesson-to-game correlation experiments.
3. Add multi-move exercises with server-side sequence validation.
4. Add accessibility and keyboard navigation review.

---

## Verification log

| Check | Result |
|---|---|
| Backend pytest suite | 24 passed |
| Browser smoke suite | Chrome: dashboard, move, PGN import, lesson |
| PyTorch policy | 2.48% top-1 / 6.68% top-3, 2.76M parameters |
| Adjacent-level benchmark | 18 games, 2/pair; higher level favored everywhere except L3 vs L4 (0.00, one deterministic line — unverified); not an Elo claim |
| Dataset audit | completed; 2,632,753 rows scanned |
| Policy sample | 39,991 rows, 32,069 / 5,016 / 2,906 grouped split |
| Trained models | Decision Tree, Logistic Regression, compact Random Forest, top-50 Gradient Boosting, MLP |
| Stockfish UCI | detected and exercised (`e2e4`, depth 10) |
| Alembic initial migration | upgrade head created 14 tables |
| JavaScript syntax | all modules parse with `node --check` |

Model accuracy is reported in `experiments/MODEL_COMPARISON.md`; it is not repeated
here so this file cannot drift from the measured artifact.
