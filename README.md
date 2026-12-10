# Adaptive Chess Intelligence Platform

A web-based chess platform where a human plays against ten progressively stronger AI configurations, receives engine-assisted move analysis, trains in a validated Learning Academy, and builds a personalized opponent model from real games.

This repository is a **working implementation with explicitly tracked research limits**, not a claim that every feature from the original brief is finished. Implemented, verified behavior is listed below; unimplemented research extensions are tracked in the roadmap.

---

## What works today

### Chess gameplay
- FastAPI backend with **python-chess as the sole authority on legality**.
- Human plays White against the AI; every move is validated server-side.
- Castling, en passant, promotion, check, checkmate, stalemate, draw detection, threefold/fivefold repetition, fifty/seventy-five move rules, and insufficient material are handled by python-chess.
- Persistent games, move records, PGN, undo/redo of complete turns, restart, and resumption from the database.
- Responsive drag-free click chessboard with legal move dots, captures, check highlighting, promotion picker, captured pieces, move list, and evaluation bar.
- PGN export and validated PGN import. Imports are strict mainline games, graded server-side, and stored as review-only records so they cannot alter level progression or the player model.

### Ten AI levels
- Factory-created level configurations from 1 to 10.
- Minimax + alpha-beta pruning, move ordering, quiescence search, positional evaluation, and controlled level randomness.
- Levels 1–6 load scikit-learn policy models; Levels 7–8 load a real PyTorch neural policy; missing artifacts degrade gracefully to policy-free search.
- Level 9 uses measured player weaknesses to bias move selection.
- Level 10 uses the official **Stockfish 17.1 UCI binary** at `stockfish/stockfish.exe` when present, with a deep alpha-beta fallback.
- Transparent progression rule: **win a level to unlock the next one**; draws and losses record attempts but do not unlock.

### Analysis
- Every player and AI move is analyzed before/after using bounded alpha-beta search.
- Centipawn loss, move quality (`Brilliant`, `Great`, `Best`, `Excellent`, `Good`, `Inaccuracy`, `Mistake`, `Blunder`, `Missed Win`, `Blind Spot`), tactical tags, and an engine explanation are persisted.
- White/draw/black win estimates are normalized to 1.0 and labeled as **heuristic estimates**, not calibrated probabilities.
- Evaluation history chart, quality distribution, tactical tags, and full move table on the Game Analysis page.

### Personalized player model
After every completed game the backend replays the stored moves and updates:
- opening move frequencies;
- average centipawn loss;
- blunder/mistake rates;
- tactical tag frequencies;
- move quality distribution;
- phase-specific CPL;
- bounded attack, defense, tactics, opening, endgame, and positional skill estimates;
- style aggression.

This is a transparent **statistical opponent model (v1)**, not a neural network. Recommendations use these measured skills plus actual lesson completion.

### Learning Academy
- Six categories: attacking, defensive, tactics, openings, endgames, strategy.
- 12 seeded lessons with FEN positions and legal SAN/UCI lines.
- Every lesson sequence is replayed with python-chess at seed time; invalid lessons fail startup.
- Interactive exercise board, server-side solution checking, demo board with step-through, explanations, alternatives, attempt history, and skill tracking.
- Recommendations select incomplete lessons from the lowest measured skill areas.
- Category and lesson counts come from database rows, never hard-coded display values.

### Analytics
- Dashboard, progress page, profile, and per-game analysis views.
- All statistics come from persisted games, moves, analyses, and lesson attempts.
- Empty states appear when there is not enough evidence; no fabricated player data is shown.

### Machine learning pipeline
- Full chunked audit of `CHESS_DATA.csv` (see [`dataset/reports/DATASET_AUDIT.md`](dataset/reports/DATASET_AUDIT.md)).
- 12 binary piece planes (768 features), 4,096 origin–destination classes.
- Deterministic sampling across the whole CSV, exact-position group split, promotion exclusion, reproducible seed, and model metadata.
- Baselines: Decision Tree, Logistic Regression (SGD log-loss), compact Random Forest, Histogram Gradient Boosting, MLP.
- PyTorch policy network: 768 → 512 → 512 → 4096 MLP, 2.76M parameters, trained on CPU; report at [`experiments/TORCH_POLICY.md`](experiments/TORCH_POLICY.md).
- Metrics: top-1/3/5 accuracy, macro F1, inference latency, model size; report at [`experiments/MODEL_COMPARISON.md`](experiments/MODEL_COMPARISON.md).
- Models are cached in memory, loaded lazily on first use, and warmed in a background thread after startup; training never runs at application startup.
- Model metadata and training history are stored in SQL; binaries stay in `trained_models/`.

Measured on the held-out **2,906** positions from the 39,991-row sample:

| Model | Top-1 | Top-3 | Top-5 | Size |
|---|---:|---:|---:|---:|
| Decision Tree | 1.31% | 3.13% | 4.30% | 854 KB |
| Logistic Regression | 3.82% | 8.50% | 12.04% | 9.6 MB |
| Random Forest (compact) | 2.37% | 4.96% | 6.37% | 12.1 MB |
| Gradient Boosting* | 3.13% | 6.50% | 8.74% | 249 KB |
| MLP | 2.96% | 6.71% | 10.19% | 14.6 MB |
| PyTorch MLP | 2.48% | 6.68% | 8.95% | 10.5 MB |

\*Gradient boosting is trained on the 50 most frequent move classes because fitting one
tree per class per iteration for all 1,743 observed labels was not deployable. Its
scores still count misses on every test label. These are move-prediction metrics, not
strength or win-probability claims.

### Software engineering
- Strategy, Factory, Command, Observer (frontend preference propagation), State, Adapter, Repository, and Service Layer patterns; see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
- Normalized SQLAlchemy schema with indexes and referential integrity.
- Alembic initial migration.
- JWT authentication, bcrypt password hashing, guest sessions, and per-user resource ownership.
- 24 backend tests passing, plus a real Chrome browser smoke suite.

---

## Dataset findings (measured, not assumed)

Audit of the supplied `CHESS_DATA.csv`:

| Property | Value |
|---|---:|
| Rows | 2,632,753 |
| Columns | 66 |
| File size | 409.9 MB |
| Board-square columns | 64 (`A1` … `H8`) |
| Move columns | `MOVE_FROM`, `MOVE_TO` |
| Empty / null cells | 0 |
| Invalid piece codes | 0 |
| Invalid origin/destination labels | 0 |
| Moves from an empty square | 0 |
| Exact duplicate rows | 0 |
| Unique board positions (hash) | 2,576,511 |
| Rows in repeated positions | 56,242 (max multiplicity 15) |
| Moves targeting rank 1/8 | 455,263 (not all are promotions) |
| Consecutive same-colour move rows | 21,814 |

Piece encoding: `WR WN WB WQ WK WP` = White rook/knight/bishop/queen/king/pawn; `LR LN LB LQ LK LP` = Black equivalents; `0` = empty.

### Hard limitations of this dataset
- **No game IDs, results, side-to-move, castling rights, en-passant target, halfmove clock, or fullmove number.**
- A from/to pair cannot encode promotion choice.
- No outcome labels, therefore this file **cannot train a win-probability model**.
- Rows are not guaranteed to be grouped into independent games.
- Repeated positions mean a random row split leaks positions. Training uses exact-position hash groups (80/10/10), but near-identical positions one move apart can still cross splits.
- Side-to-move can be inferred only by looking at the moved piece, which is target-derived. We deliberately do **not** feed it back as a feature. The learned policy is therefore a board-to-move prior, not a complete policy, and has low top-1 accuracy on unseen boards.
- The WDL panel uses a documented logistic mapping of search evaluation. It is not a calibrated win-probability model.

See the full JSON audit and methodology in [`dataset/reports/`](dataset/reports/).

---

## Project structure

```
CHESS-INTELLIGENCE/
├── backend/
│   ├── main.py                 # FastAPI app, lifespan, static frontend
│   ├── api/                    # auth, games, ai, levels, learning, analytics
│   ├── core/                   # settings, password/JWT security
│   ├── database/               # engine, session, Base
│   ├── models/                 # normalized SQLAlchemy entities
│   ├── repositories/           # persistence abstraction
│   ├── services/               # gameplay, levels, profile, learning
│   ├── chess_engine/           # evaluation and alpha-beta/quiescence search
│   ├── ai/                     # level factory, AI context
│   ├── analytics/              # move classification, tactics, WDL
│   ├── machine_learning/       # features, policy inference, training
│   ├── patterns/               # adapter, command, observer, state, strategy
│   ├── learning/               # reserved for future content services
│   └── tests/                  # pytest suite
├── frontend/
│   ├── index.html              # dashboard
│   ├── game.html               # play
│   ├── levels.html             # ten levels
│   ├── learning.html           # academy
│   ├── analysis.html           # game review
│   ├── progress.html           # skill and CPL trends
│   ├── profile.html            # player model
│   ├── settings.html           # local preferences
│   ├── css/                    # design system + board/learning/analysis
│   └── js/                     # ES modules, shared board, API client
├── alembic/                    # initial schema migration
├── dataset/reports/            # measured audit outputs
├── experiments/                # model comparison reports
├── scripts/                    # audit, training, re-evaluation, benchmarks
├── tests/e2e/                  # Chrome browser smoke tests
├── trained_models/             # joblib models + metadata
├── stockfish/                  # local UCI binary (ignored by git)
├── requirements.txt
├── .env.example
└── README.md
```

---

## Quick start

### Prerequisites
- Python **3.12** (tested)
- A modern browser
- Optional but recommended for Level 10 analysis strength: Stockfish 17.1 Windows AVX2 binary

### 1. Create the environment

Windows (Git Bash, PowerShell, or cmd all work with the `.venv` paths):

```bash
py -3.12 -m venv .venv
source .venv/Scripts/activate        # Git Bash
# .venv\Scripts\activate           # cmd / PowerShell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

macOS/Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

Set a strong `SECRET_KEY`. SQLite is the default. For PostgreSQL:

```bash
# .env
DATABASE_URL=postgresql+psycopg://chess:chess@localhost:5432/chess_intelligence
```

Then apply migrations:

```bash
alembic upgrade head
```

Development can also auto-create tables at startup. PostgreSQL is supported by the
SQLAlchemy layer; the tests in this milestone run on SQLite.

### 3. Seed levels and lessons

```bash
python -m backend.seed
```

### 4. Run

```bash
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. Interactive API docs: <http://127.0.0.1:8000/docs>.

The first visit creates a guest session automatically. Use **Sign in / Create account** in the sidebar or Profile page to retain progress.

### 5. Optional PyTorch and browser-test dependencies

```bash
pip install -r requirements-torch.txt   # Level 7–8 neural policy
pip install -r requirements-dev.txt     # Playwright browser smoke tests
```

The app runs without PyTorch; Levels 7–8 fall back to search when the neural
artifact cannot be loaded.

### 6. Stockfish (optional but already detected if present)

The application looks for:

```
stockfish/stockfish.exe
```

Official binary: <https://github.com/official-stockfish/Stockfish/releases/tag/sf_17.1>.
Download `stockfish-windows-x86-64-avx2.zip`, extract the `.exe`, and place/rename it at that path. The engine is invoked only through its UCI interface. Without it, Level 10 falls back to deep alpha-beta and the UI reports `Search fallback`.

---

## Dataset audit

```bash
python scripts/inspect_dataset.py
```

This streams all 2.63M rows in chunks and writes:
- `dataset/reports/dataset_audit.json`
- `dataset/reports/DATASET_AUDIT.md`

Expected runtime is roughly 5 minutes on the test machine.

## Train / re-evaluate the policy models

```bash
python -m backend.machine_learning.train_models --sample-size 40000
```

This writes joblib models and metadata to `trained_models/`, report files to
`experiments/`, and model/training metadata to the database. It does not run on
application startup.

To re-evaluate existing models with corrected class-label mapping and train the
gradient-boosting baseline:

```bash
python scripts/evaluate_saved_models.py
```

To train the PyTorch policy used by Levels 7–8:

```bash
python scripts/train_torch_policy.py
```

See [`experiments/MODEL_COMPARISON.md`](experiments/MODEL_COMPARISON.md) and
[`experiments/TORCH_POLICY.md`](experiments/TORCH_POLICY.md) for measured results.

## Level match benchmark

```bash
python scripts/benchmark_levels.py --games 2 --max-plies 80 --time-limit 0.35
```

This runs headless games between adjacent levels and writes
[`experiments/LEVEL_BENCHMARK.md`](experiments/LEVEL_BENCHMARK.md). It is telemetry,
**not an Elo rating**: the default sample is small and the time cap changes the
deployed configurations. A credible rating needs a much larger, uncapped run.

## Tests

```bash
python -m pytest backend/tests -q
```

Current result: **24 passed**. The suite covers authentication boundaries, guest sessions, game creation, locked levels, illegal moves, legal moves and AI reply, undo/redo, ownership isolation, AI legality, mate analysis, WDL normalization, lesson validation, PGN import validation, analytics, level unlocking, feature encoding, and known rules fixtures.

Browser smoke tests (server must be running):

```bash
python tests/e2e/test_smoke.py
```

This drives installed Chrome through dashboard loading, a real move, PGN import,
and a lesson solution reveal, while failing on uncaught page errors.

Frontend modules are checked with `node --check`; the project deliberately has no frontend build step.

---

## Level configuration

| Level | Name | AI configuration |
|---:|---|---|
| 1 | First Steps | Decision Tree policy, policy-only selection |
| 2 | Opening Principles | Logistic Regression + 1-ply search |
| 3 | The Ensemble | Random Forest + alpha-beta |
| 4 | Rising Pressure | Alpha-beta + quiescence (policy-free; see note below) |
| 5 | Pattern Recognition | MLP policy + 3-ply search |
| 6 | Tactical Awareness | MLP + tactical/positional search |
| 7 | The Strategist | PyTorch policy + minimax/alpha-beta |
| 8 | Deep Calculation | PyTorch policy + deep search + quiescence |
| 9 | The Profiler | Statistical player model + adaptive search |
| 10 | Grandmaster | Stockfish UCI; deep alpha-beta fallback |

These are algorithmic configurations, **not guaranteed Elo ratings**. A small, time-capped adjacent-level benchmark has been run, but it is not statistically credible calibration. The level factory and per-level configs are in `backend/ai/levels.py`.

Level 4 runs policy-free at depth 3 with quiescence. Measured head-to-head play (see
[`experiments/LEVEL_BENCHMARK.md`](experiments/LEVEL_BENCHMARK.md)) showed its top-50
Gradient Boosting prior — limited to the 50 most frequent move classes so it trains
and responds in playable time — steered search into losing lines, so the prior was
disabled. In the deterministic two-game-per-pair benchmark every adjacent pair
favors the higher level except L3 vs L4 (L3 won both colors from the standard start);
that ordering is explicitly unverified until varied-start matches are run. Level 3
uses the compact Random Forest described above.

---

## Design notes and honest limitations

Implemented now:
- Real backend game state, persistence, rules, AI, analysis, lessons, analytics, authentication.
- Ten distinct level strategies with actual search/ML/Stockfish differences.
- Personalized statistical behavior model and recommendations.
- Reproducible training pipeline and measured reports.
- Design patterns used to solve concrete seams (AI selection, commands, persistence, lifecycle, external engine, etc.).

Not yet finished (roadmap):
1. Train on the full 2.63M rows and compare against stronger, context-aware models.
2. PyTorch **value** network with side-to-move and castling/en-passant context from a richer dataset; a policy network is now implemented, but the supplied CSV has no value/outcome labels.
3. Calibrated WDL model trained on outcome-labelled games or self-play; current WDL is explicitly an estimate.
4. WebSocket streaming for live multi-client updates; the current client updates from authoritative REST responses.
5. PGN variation browsing. Mainline PGN import and export now work.
6. Neural personalized model and controlled incremental learning/version rollback.
7. Statistically credible AI-strength calibration plus adaptation A/B and lesson-to-game correlation experiments.
8. Broader frontend interaction coverage; the Chrome smoke suite covers the primary flows.
9. PostgreSQL-specific CI verification and production deployment hardening.
10. Calibrated level difficulty from a large uncapped match sample rather than a small capped run.

No accuracy, confidence, player statistic, or strength number in the UI is invented. When a measurement does not exist, the interface shows an empty or unmeasured state.

---

## Documentation

- [Architecture, UML, ER, sequence and data-flow diagrams](docs/ARCHITECTURE.md)
- [Development roadmap and phase checklist](docs/ROADMAP.md)
- [Dataset audit](dataset/reports/DATASET_AUDIT.md)
- [Experiment A: model comparison](experiments/MODEL_COMPARISON.md)
- [Experiment B: PyTorch policy](experiments/TORCH_POLICY.md)
- [Level match benchmark](experiments/LEVEL_BENCHMARK.md)

## Security notes

- Secrets belong in `.env`, which is ignored. Never commit it.
- The development default `SECRET_KEY` must be replaced before any shared deployment.
- bcrypt hashes passwords; JWT tokens are time-limited.
- All game, lesson, and analytics queries are scoped to the authenticated user.
- Guest accounts are convenience sessions, not a production identity system.
- CORS is limited to the configured local origins.

## Third-party components

- [python-chess](https://python-chess.readthedocs.io/) — rules and UCI adapter.
- [Stockfish](https://stockfishchess.org/) — optional strong chess engine, GPLv3; binary is not committed.
- FastAPI, SQLAlchemy, scikit-learn, pandas, NumPy, Alembic, PyJWT, bcrypt.
