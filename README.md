# Adaptive Chess Intelligence Platform

A web-based chess platform where a human plays against ten progressively stronger AI configurations, receives engine-assisted move analysis, trains in a validated Learning Academy, and builds a personalized opponent model from real games.

This repository is a **working implementation with explicitly tracked research limits**, not a claim that every feature from the original brief is finished. Implemented, verified behavior is listed below; unimplemented research extensions are tracked in the roadmap.

---

## How to run the project

The backend and the frontend run together in one command. FastAPI also serves the HTML, CSS, and JavaScript from `frontend/`, so there is no second server and no frontend build step.

### 1. One-time setup (only the first time)

```bash
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m backend.seed
```

On macOS or Linux, use `python3.12 -m venv .venv`, `source .venv/bin/activate`, and `pip install -r requirements.txt` instead.

### 2. Start the app (one line)

From the project folder:

```bash
.venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

From any folder, in one line:

```bash
cd "E:/New folder (2)/Python/Machine Learning/ML Project - 2" && .venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Add `--reload` to restart the server automatically after you save a Python file.

### 3. Open in the browser

- http://127.0.0.1:8000 — splash page with Sign in, Create account, and Continue as guest, then the dashboard.
- http://127.0.0.1:8000/docs — interactive API docs.

### 4. Stop

Press Ctrl+C in the terminal that runs the server.

The SQLite database file `chess_intelligence.db` is created in the project root on first start, and levels and lessons are seeded if they are missing. Full setup details, PostgreSQL, PyTorch, and Stockfish are in [Quick start](#quick-start) below.

---

## What works today

### Chess gameplay
- FastAPI backend with **python-chess as the sole authority on legality**.
- Human chooses White or Black before a game; every move is validated server-side.
- Castling, en passant, promotion, check, checkmate, stalemate, draw detection, threefold/fivefold repetition, fifty/seventy-five move rules, and insufficient material are handled by python-chess.
- Persistent games, move records, PGN, undo/redo of complete turns, restart, and resumption from the database.
- Responsive drag-free click chessboard with legal move dots, captures, check highlighting, promotion picker, captured pieces, move list, and evaluation bar.
- PGN export of any finished or running game.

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
- Quality distribution, tactical tags, and full move table on the Game Analysis page.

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

#### How the AI learns your moves (step by step)

Two different learning systems exist in this project. Keep them apart:

1. **The six policy models** (Decision Tree, Logistic Regression, Random Forest, MLP, PyTorch) learn from the dataset `CHESS_DATA.csv` only. Nobody trains them during a game. They learn offline, once, from 39,991 sampled positions (see *Models explained* below). At play time they only guess which move a human probably plays in a position.
2. **The player model** learns from *you*, after each finished game. This is the learning that changes the opponent. It is plain counting and simple formulas — no neural network, no training loop.

The player-model steps, exactly as the code does them (`backend/services/profile_service.py`, called from `backend/services/game_service.py` when a game ends — mate, draw, or resign):

1. The server rebuilds your board move by move from the stored moves of that one finished game.
2. For each of *your* moves only (AI moves are skipped for the statistics, but they still advance the board), it reads the saved move grade: centipawn loss, quality label (Best, Mistake, Blunder, …), and tactical tags.
3. It counts, for that game: average centipawn loss; blunder + blind-spot rate; mistake + inaccuracy rate; the average loss in the opening (first 10 full moves), middlegame, and endgame (total non-king material below 2,200 counts as endgame); the average loss on moves made while your king was under attack; how often your moves were captures, checks, or checkmates (the aggressive share); and your opening moves in SAN text.
4. It turns those counts into six skill scores from 0 to 100 with fixed formulas. Bad averages lower the score. Examples: defence = 100 − (average loss under attack ÷ 10); tactics = 100 − (blunder rate × 100) − (mistake rate × 25); openings and endgames = 100 − (phase average loss ÷ 8). All scores are clamped to the 0–100 range.
5. The result is merged into one JSON value on your profile row (`player_profiles.behavior`): `games_analyzed`, `avg_centipawn_loss`, blunder/mistake rates, quality and tag counts, the last 100 opening moves, phase losses, the six skills, and `style.aggression`. Lesson attempts are *not* part of this value; they live in their own tables and are read separately.

How the learned model is then used:

- **Level 9 (The Profiler) only.** Before the search chooses a move, `AIPlayer._adaptive_bias` (`backend/ai/player.py`) adds a small score bonus to moves that attack your weak measured area: checks get a bonus when your defence score is below 60, and captures get a bonus (scaled by the captured piece value) when your tactics score is below 60. Levels 1–8 and 10 never read the player model. If you have played fewer than 3 games, the bonus is 0 — the AI does not pretend to know you yet.
- **Lesson recommendations.** `LearningService.recommendations` (`backend/services/learning_service.py`) sorts the six skill areas from lowest to highest and offers an unfinished Beginner lesson from your weakest area first (up to 4 suggestions), with the reason shown. Lesson scores from the exercise board also update `player_skill_stats` separately.
- **Progress and profile pages.** The same JSON feeds the skills chart, phase centipawn-loss trend, and most-common-mistake summary.

Honest limits: the model only updates after a *finished* game (wins, losses, draws, resigns) and only from that game's graded moves. It does not adjust mid-game, it does not store your clock habits, and opening history is capped at the last 100 moves. It is descriptive counting, not machine learning in the training sense.

#### How the code works, folder by folder

Startup: `backend/main.py` creates tables if missing, seeds the 10 levels and 12 lessons (`backend/seed.py` plays every lesson line through python-chess and fails loudly if a line is illegal), starts a background thread that loads the model files into memory, serves the `frontend/` pages, and closes the Stockfish process on shutdown.

| Folder | Job |
|---|---|
| `backend/api/` | Thin HTTP layer. Reads JSON, checks the token (`deps.py`), calls a service, sends JSON back. Files: `auth.py`, `games.py`, `ai.py`, `levels.py`, `learning.py`, `analytics.py`. |
| `backend/services/` | Business rules and database transactions. `game_service.py` (create game, play move, AI reply, undo/redo, resign, finish), `level_service.py` (win unlocks next level), `profile_service.py` (player model above), `learning_service.py` (lessons, checking answers, skill stats, recommendations). |
| `backend/repositories/` | The only layer that writes SQL: users, games, levels/progress, lessons/attempts/skills. |
| `backend/models/models.py` | The 13 database tables (see *Sign-in and sign-up database* below). |
| `backend/schemas/requests.py` | Request shapes checked at the edge (email and username rules, level 1–10, move length). |
| `backend/core/` | Settings (`config.py`, reads `.env`) and password/token helpers (`security.py`: bcrypt hashes, JWT issue/check). |
| `backend/database/session.py` | Database engine, session factory, and the per-request session. |
| `backend/chess_engine/` | Board scoring (material, piece-square tables, king safety) and search (negamax, alpha-beta pruning, quiescence capture-only checks). No database access. |
| `backend/ai/` | `levels.py` — one `LevelConfig` per level in `LevelFactory`; `player.py` — `AIPlayer.choose`: Stockfish if level 10 and available, policy-only choice at level 1, otherwise search with policy scores, level randomness, and the Level 9 player-model bonus. |
| `backend/analytics/move_analysis.py` | Grades every move (yours and the AI's): searches before and after the move, computes centipawn loss, the quality label, tactical tags (fork, pin, sacrifice, …), the White/Draw/Black estimate, and a short text explanation. Runs at a small fixed depth so a move stays fast. |
| `backend/machine_learning/` | `features.py` — board to 768 numbers and move class coding; `policy.py` — loads model files lazily, caches them, and returns scores only for legal moves; `torch_policy.py` — PyTorch adapter; `train_models.py` — offline training (never at startup). |
| `backend/patterns/` | Small reusable designs: Strategy (`LevelConfig`, `MoveStrategy`), Factory (`LevelFactory`), Command (`MoveCommand`, used for undoable moves), State (`GameState` game lifecycle), Adapter (Stockfish process), Observer seam (frontend preferences in `prefs.js`). |
| `frontend/` | 9 pages (`splash`, `index`, `game`, `levels`, `learning`, `analysis`, `progress`, `profile`, `settings`), hand-written CSS, and vanilla ES-module JavaScript with no build step. `api.js` holds the token and makes all requests; `auth.js` holds shared sign-in/sign-up checks; `chessboard.js` draws the board and highlights legal moves; `game.js` owns the game page (turn text, win estimate bar, timers, resign); `layout.js` owns the sidebar and account panel. |
| `alembic/versions/` | Saved database changes, applied in order (`alembic upgrade head`). |
| `scripts/` | Offline tools only: dataset audit, model re-evaluation, level benchmark. Nothing here runs at startup. |
| `backend/tests/`, `tests/e2e/` | 28 backend tests plus the Chrome browser smoke suite. |

One move, end to end: the game page sends UCI text (for example `e2e4`) with your token → `POST /api/games/{id}/move` → the service rebuilds the board from stored moves, checks legality and turn with python-chess, grades your move, asks `AIPlayer` for a reply (it also checks that reply is legal), grades the reply → if the game ended, level progress and the player model are updated → everything commits in one transaction → the server returns the full game state and the page redraws from it. The page keeps no copy of the truth.

Chess position text used here: **FEN** is one text line that stores a full position (pieces, turn, castling rights). **UCI** is a short move text, for example `e2e4` (from square, to square) and `e7e8q` for a promotion. **SAN** is the normal chess notation, for example `Nf3` or `Qxh5+`.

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
- 28 backend tests passing, plus a real Chrome browser smoke suite.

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
│   ├── game.html               # play (board, timers, resign, evaluation bar)
│   ├── levels.html             # ten levels
│   ├── learning.html           # academy
│   ├── analysis.html           # game review
│   ├── progress.html           # skill and CPL trends
│   ├── profile.html            # player model
│   ├── settings.html           # local preferences
│   ├── css/                    # design system + board/learning/analysis/splash
│   └── js/                     # ES modules, shared board, API client
├── alembic/                    # database migrations (run: alembic upgrade head)
├── docs/                       # architecture diagrams and roadmap
├── PROJECT_README.md           # long technical reference (second README)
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

Open <http://127.0.0.1:8000> (the splash page). Interactive API docs: <http://127.0.0.1:8000/docs>.

The site opens on a splash page with **Sign in**, **Create account**, and **Continue as guest**. The guest button creates a throwaway session; sign-in and sign-up keep progress across browsers. You can also open the account panel from the sidebar later.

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

Current result: **28 passed**. The suite covers authentication boundaries, guest sessions, game creation, locked levels, illegal moves, legal moves and AI reply, undo/redo, ownership isolation, AI legality, mate analysis, WDL normalization, lesson validation, analytics, level unlocking, feature encoding, black-side games, and resign.

Browser smoke tests (server must be running):

```bash
python tests/e2e/test_smoke.py
```

This drives installed Chrome through dashboard loading, a real move,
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
5. PGN variation browsing. PGN export now works.
6. Neural personalized model and controlled incremental learning/version rollback.
7. Statistically credible AI-strength calibration plus adaptation A/B and lesson-to-game correlation experiments.
8. Broader frontend interaction coverage; the Chrome smoke suite covers the primary flows.
9. PostgreSQL-specific CI verification and production deployment hardening.
10. Calibrated level difficulty from a large uncapped match sample rather than a small capped run.

No accuracy, confidence, player statistic, or strength number in the UI is invented. When a measurement does not exist, the interface shows an empty or unmeasured state.

---

## Models explained — what each model does, and how it is used here

All six learned models predict the same thing: given a board position, which move is most likely. None of them decides legality — python-chess does that — and none of them predicts who will win. The dataset has no game results, so no win-probability model can be trained from it.

Shared input and output (same for training and for play, in `backend/machine_learning/features.py`):

- Input: 12 binary planes × 64 squares = **768 features**. Plane order: `WP WN WB WR WQ WK LP LN LB LR LQ LK` (White/Black × pawn, knight, bishop, rook, queen, king). A `1` means that piece type and colour is on that square.
- Output: **4,096 classes** = `64 × from_square + to_square`.
- Training data: a deterministic sample of **39,991 rows** from `CHESS_DATA.csv`, split by exact board-position hash into **32,069 train / 5,016 validation / 2,906 test** (seed 42). Promotions are excluded because a from/to pair cannot say which piece the pawn became.
- At play time the model scores moves, the scores are kept only for moves that are legal on the current board, and search (levels 2–8) or the policy alone (level 1) chooses the actual move. Measured results below are from that held-out 2,906-row test set (`experiments/MODEL_COMPARISON.md`, `experiments/TORCH_POLICY.md`, `trained_models/metadata.json` + `pytorch_metrics.json`). Low top-1 values are expected: exact-move prediction from bare piece placement, with no side-to-move given, is a hard 4,096-way task. These numbers measure move prediction, not playing strength.

| Model | Type | Used by | Top-1 | Top-3 | Top-5 | Size |
|---|---|---|---:|---:|---:|---:|
| Decision Tree | `DecisionTreeClassifier`, max depth 22, `min_samples_leaf=3` | Level 1 policy | 1.31% | 3.13% | 4.30% | 854 KB |
| Logistic Regression | `SGDClassifier(loss="log_loss")`, 25 iterations | Level 2 policy | 3.82% | 8.50% | 12.04% | 9.6 MB |
| Random Forest (compact) | 30 trees, max depth 18, `min_samples_leaf=5` | Level 3 policy | 2.37% | 4.96% | 6.37% | 12.1 MB |
| Gradient Boosting | Histogram Gradient Boosting, 8 iterations, top-50 move classes only | Saved artifact; no level serves it (see below) | 3.13% | 6.50% | 8.74% | 249 KB |
| MLP (scikit-learn) | `MLPClassifier`, one hidden layer of 256 units, early stopping | Levels 5–6 policy | 2.96% | 6.71% | 10.19% | 14.6 MB |
| PyTorch MLP | 768 → 512 → 512 → 4096, dropout 0.15, AdamW, 24 epochs, CPU, 2,757,632 parameters | Levels 7–8 policy | 2.48% | 6.68% | 8.95% | 10.5 MB |

Notes, in plain terms:

- **Decision Tree (Level 1).** The simplest model. It picks moves from the single most likely pattern it learned, with extra randomness added on purpose so a beginner does not face identical perfect replies. No board search is used at this level.
- **Logistic Regression (Level 2).** Gives a probability for every move, then a shallow 1-ply search checks the immediate result.
- **Random Forest (Level 3).** Many decision trees voting together, reduced to a compact 30-tree version so the model file and loading time stay practical for a web game. Search depth is 2.
- **Gradient Boosting (saved, not served).** Training this type of model needs one tree per move class per round, so it was limited to the 50 most common moves to stay usable. In head-to-head test games its guidance made Level 4 search choose losing lines, so Level 4 now plays with search only and this artifact is kept only as a training record. Its test scores still count every missed rare move.
- **MLP, scikit-learn (Levels 5–6).** A small neural network trained with scikit-learn. Its move scores guide a 3-ply search with quiescence (extra capture-only checking so the engine does not stop in the middle of a tactic).
- **PyTorch MLP (Levels 7–8).** A larger neural network trained with PyTorch on CPU. Same role as the MLP above, with deeper search (Level 7: depth 3; Level 8: depth 4) and less added randomness.
- **Classical search (all levels, and every move grade).** `backend/chess_engine/` evaluates positions with material values, piece-square tables, bishop-pair and rook-file bonuses, then searches with negamax + alpha-beta pruning and quiescence. This search, not the learned models, is what makes moves tactically sound at Levels 4–9. Every played move is also graded by this search: centipawn loss, quality label (`Brilliant` … `Blunder`), tactical tags, and a heuristic White/Draw/Black estimate that always sums to 1. That estimate is a display aid from the evaluation score — it is not a calibrated win probability.
- **Statistical player model (Level 9, and lesson advice).** Not a neural network. After each finished played game, the backend updates simple measured facts about you — average centipawn loss, blunder and mistake rates, opening habits, and phase-specific scores (opening/middlegame/endgame) — and turns them into 0–100 skill estimates stored as JSON in `player_profiles.behavior`. Level 9 uses weak measured areas (for example defence under check) to bias its move choice; the Learning Academy uses the same scores to recommend the lesson you need most.
- **Stockfish (Level 10).** The external Stockfish 17.1 program, called through its text control protocol (UCI) when `stockfish/stockfish.exe` is present. If it is absent or fails, Level 10 falls back to the built-in deep search, and the health check at `/api/health` reports `stockfish_available` as true or false.
- **Level progression is not a model.** Winning a level unlocks the next one. A draw or a loss records the attempt but does not unlock it. These are rules enforced by the server (`backend/services/level_service.py`), not predictions, and the levels are configurations to test against — not Elo ratings.

Model files live in `trained_models/` (`.joblib` for scikit-learn, `.pt` for PyTorch). The database stores only their metadata and training history (`model_versions`, `training_history` tables), never the binaries. Models load lazily on first use and are warmed in a background thread after startup; training never runs at startup.

To retrain: `python -m backend.machine_learning.train_models --sample-size 40000` (scikit-learn models), `python scripts/evaluate_saved_models.py` (re-measure saved models and train the gradient-boosting record), `python scripts/train_torch_policy.py` (PyTorch model). Full measured reports: [`experiments/MODEL_COMPARISON.md`](experiments/MODEL_COMPARISON.md) and [`experiments/TORCH_POLICY.md`](experiments/TORCH_POLICY.md).

---

## Project architecture — how the pieces fit together

The project is one Python program. FastAPI serves both the JSON API and the static frontend pages from the same process and port. There is no separate frontend server and no build step for the browser code.

```
Browser pages (frontend/*.html + frontend/js/*.js, served at / by FastAPI)
  sign-in / create-account modal, chessboard, dashboard, lessons, analysis
        |
        |  HTTP JSON, Authorization: Bearer <JWT token>   (see frontend/js/api.js)
        v
backend/main.py  — app entry point: CORS, routers, /api/health, static frontend mount
        |
        v
backend/api/  — thin HTTP layer: auth, games, ai, levels, learning, analytics (+ deps.py token check)
        |
        v
backend/services/  — business rules and transactions: game_service, level_service,
                     profile_service (player model), learning_service
        |
        v
backend/repositories/  — the only layer that writes SQL: users, games,
                         levels/progress, lessons/attempts/skills
        |
        v
backend/models/models.py  — SQLAlchemy tables (see database section below)
        |
        v
Database: SQLite file chess_intelligence.db by default (PostgreSQL via DATABASE_URL)
        |
        +-- backend/chess_engine/   evaluation + alpha-beta/quiescence search (no database access)
        +-- backend/ai/             LevelFactory configs (levels.py) + AIPlayer move choice (player.py)
        +-- backend/analytics/      move grading, tactical tags, WDL estimates (move_analysis.py)
        +-- backend/machine_learning/ features, policy loading, PyTorch adapter, training
        +-- backend/patterns/       Strategy, Command (undoable moves), State (game lifecycle),
        |                           Adapter (Stockfish), Observer (frontend preferences;
        |                           backend/patterns/observer.py is the documented observer seam)
        +-- stockfish/stockfish.exe optional external engine process (Level 10)
        +-- trained_models/         model binaries on disk; metadata rows in the database
```

How one move flows through the system:

1. The board page sends the chosen move (UCI text such as `e2e4`) to `POST /api/games/{id}/move` with the user's token.
2. `backend/api/games.py` checks the token and hands the request to `GameService`. The service rebuilds the board from the moves already stored in the database and checks with python-chess that the move is legal and that it really is the player's turn. Illegal moves are rejected (HTTP 422) and nothing is saved.
3. The move is graded before and after (`backend/analytics/move_analysis.py`): centipawn loss, quality label, tactical tags, and the heuristic White/Draw/Black estimate are stored with the move.
4. The AI replies. `AIPlayer` reads the level's `LevelConfig` from `LevelFactory` (`backend/ai/levels.py`): policy-only at Level 1, policy-guided search at Levels 2–8, player-model-biased search at Level 9, Stockfish (or deep-search fallback) at Level 10. The AI move is checked for legality the same way and graded the same way.
5. If the game has ended, level progression is updated (only a win unlocks the next level) and the statistical player model is refreshed from the stored moves. Everything is saved in the database, and the full current game state is returned to the page as JSON. The page never keeps its own copy of the truth — it asks the server again after each action (move, undo, redo, restart).

Side choice, clocks, and resign: on the Levels page, Play as White or Black before starting a game. As White you move first. As Black the AI plays White and makes the opening move when the game is created (`POST /api/games` with `player_color: "black"`), then it is your turn; the board is oriented to your chosen colour (the flip button still works). Each player strip shows an elapsed clock (`m:ss`) that counts up only for the side to move: it starts and stops automatically after every move, switches sides when the turn changes, and stops at game over. Elapsed values are stored on the game as `white_ms` / `black_ms`. The Resign button asks for confirmation, then `POST /api/games/{id}/resign` ends the game instantly, records a loss against the AI's colour, stops both clocks, and shows the result modal; resigning a finished game is rejected (HTTP 409).

Lessons are interactive: the exercise board accepts clicks or a typed move (for example `a1a8`), the Hint button gives two levels of clue (first the piece, then the destination square) and hint use and mistakes are counted beside the exercise, the guided demonstration board offers Previous, Next, and Play all controls, and the concept panel lists key points and how to use the lesson. After a correct solution the Next lesson button opens the following lesson.

Startup (`backend/main.py` lifespan): tables are created if missing, levels and lessons are seeded if missing (`backend/seed.py` replays every lesson line with python-chess and fails loudly on an illegal line), model files are warmed in a background thread, and the Stockfish process is closed on shutdown. Request shapes are validated at the API edge with Pydantic models (`backend/schemas/requests.py`): email and username rules on sign-up, level between 1 and 10, move text length, lesson answer limits.

Main folders: `backend/api` (HTTP endpoints), `backend/services` (rules), `backend/repositories` (SQL), `backend/models` (tables), `backend/core` (settings + password/token helpers), `backend/database` (engine and session), `backend/chess_engine`, `backend/ai`, `backend/analytics`, `backend/machine_learning`, `backend/patterns`, `frontend` (pages, hand-written CSS, ES-module JavaScript with no framework), `scripts` (dataset audit, training, re-evaluation, level benchmark — all offline, none run at startup), `tests/e2e` (browser smoke tests), `experiments` and `dataset/reports` (measured reports). Deeper diagrams: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Sign-in and sign-up database

Accounts are stored in the same relational database as games and lessons. The default is a local SQLite file; PostgreSQL works through the same settings value.

Where it lives:

- Engine and sessions: `backend/database/session.py` (`Base`, the SQLAlchemy engine, and the per-request `get_db` dependency). Table definitions: `backend/models/models.py`. All user SQL goes through `backend/repositories/user_repository.py`; the API layer (`backend/api/auth.py`) and the token check (`backend/api/deps.py`) sit above it.
- Default connection string: `sqlite:///./chess_intelligence.db` (the file `chess_intelligence.db` in the project root; `.env.example` shows the same default). To use PostgreSQL instead, set `DATABASE_URL=postgresql+psycopg://user:password@host:5432/chess_intelligence` in `.env`, install the PostgreSQL driver already listed in `requirements.txt`, and run `alembic upgrade head`.
- Tables are also auto-created at startup in development (`seed_database()` calls `create_tables()`), and `python -m backend.seed` can be run by hand. Migrations live in `alembic/versions/` (initial schema, then a revision adding `games.source`). The SQLite data file and test database files are ignored by git (`*.db` in `.gitignore`); database code under `backend/database/` is normal tracked source.

The `users` table (one row per account, guest or registered):

| Column | Meaning |
|---|---|
| `id` | Integer primary key |
| `email` | Unique, indexed. Stored lower-cased and trimmed. Sign-up is rejected with HTTP 409 if the email already exists |
| `username` | Unique, indexed. Sign-up is rejected with HTTP 409 if the name is taken |
| `hashed_password` | bcrypt hash of the password — the plain password is never stored. Passwords must be at least 8 characters (sign-up returns HTTP 422 otherwise) |
| `is_guest` | True for automatically created guest sessions, false for registered accounts |
| `created_at` | Account creation time (UTC) |

Related tables for an account: `player_profiles` (one-to-one with `users`; display name, current/highest level, win/loss/draw totals, and the JSON `behavior` player model), `games`, `level_progress`, `lesson_attempts`, and `player_skill_stats`. Deleting a user cascades to their profile, games, progress, attempts, and skills. Every game, lesson, and analytics query is scoped to the signed-in user's id, so one account cannot read another account's records (an unknown game id returns HTTP 404, not another player's game).

Sign-in flow:

| Step | What happens |
|---|---|
| Sign up | `POST /api/auth/register` with email, username, password. The server checks for duplicate email/username (HTTP 409), hashes the password with bcrypt, creates the `users` row plus its `player_profiles` row plus the 10 level-progress rows, and returns a token. The browser form is **Create account** in the sign-in modal (`frontend/js/layout.js`). |
| Sign in | The splash page (`frontend/splash.html` + `frontend/js/splash.js`) calls `POST /api/auth/login` with email and password. Unknown email and wrong password both return the same HTTP 401 message. Level progress rows are ensured, then a token is returned. |
| Guest | `POST /api/auth/guest` creates a throwaway account (`guest-…@local.invalid`, `is_guest` true) when the visitor clicks **Continue as guest** on the splash page (`frontend/splash.html`). The token is kept in browser local storage. |
| Token | A JWT (HS256, signed with `SECRET_KEY`) carrying the user id, valid 7 days by default (`ACCESS_TOKEN_EXPIRE_MINUTES=10080`). The page sends it as `Authorization: Bearer …`. `backend/api/deps.py` verifies it on protected endpoints and returns HTTP 401 when it is missing, expired, or for a deleted user. `GET /api/auth/profile` returns the current account plus profile summary. |
| Sign out | Browser-side only (the token is discarded). There is no server-side token list, so a token stays valid until it expires — treat tokens like passwords and keep `SECRET_KEY` secret and long. |

Set a strong `SECRET_KEY` in `.env` before any shared deployment; the built-in development default must not be used outside local testing. Password hashing and token helpers live in `backend/core/security.py`.

Tests: the suite creates a temporary SQLite file in the system temp folder (`backend/tests/conftest.py`), and deletes it after the run. Tests never touch your real database, and the project keeps one database file only. `backend/tests/test_api.py` covers guest sessions, sign-up then sign-in then profile, duplicate sign-up rejection, wrong-password rejection, and protected endpoints returning HTTP 401 without a token.

Other database tables (13 application tables in total, plus Alembic's own `alembic_version`): `levels` (seeded level definitions), `level_progress` (per-user unlock/win/loss/draw state), `games` (one row per played game, with result, PGN, and current FEN), `moves` and `move_analysis` (one row per half-move and its grade), `lesson_categories`, `lessons`, `lesson_attempts`, `player_skill_stats`, `model_versions` and `training_history` (model registry: file path, parameters, and measured metrics as JSON).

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
