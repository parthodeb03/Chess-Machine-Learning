# Adaptive Chess Intelligence Platform — Complete Project Documentation

> **This is the only README for this repository.** It is the complete project document: the quick
> start, how to run the app, how to watch the database, and the full technical reference. It explains,
> end to end, how the entire project works — every module, the architecture, the dataset, all six ML
> models, the ten AI levels, the design patterns, the database, the API, the frontend, and the
> workflows. Every claim here is grounded in the code as it exists today; where the system has real
> limitations, they are stated plainly rather than smoothed over. If you only read one part, read
> [Quick start](#quick-start-how-to-run-the-project) and [§1](#1-what-the-project-is).
>
> Deeper companions: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) (diagrams and risk register) ·
> [`docs/ROADMAP.md`](docs/ROADMAP.md) (phase checklist and verification log) ·
> [`experiments/`](experiments/) (measured ML/benchmark reports) ·
> [`dataset/reports/DATASET_AUDIT.md`](dataset/reports/DATASET_AUDIT.md)

---

## Table of contents

- [Quick start — how to run the project](#221-quick-start--how-to-run-the-project)
- [How to watch the database](#222-how-to-watch-the-database-see-the-stored-data)

1. [What the project is](#1-what-the-project-is)
2. [Repository map](#2-repository-map)
3. [Technology stack](#3-technology-stack)
4. [System architecture](#4-system-architecture)
5. [The dataset](#5-the-dataset)
6. [Machine learning: features, models, metrics](#6-machine-learning-features-models-metrics)
7. [The ten AI levels](#7-the-ten-ai-levels)
8. [Chess engine: evaluation and search](#8-chess-engine-evaluation-and-search)
9. [Move analysis and quality grading](#9-move-analysis-and-quality-grading)
10. [Player modelling and personalization](#10-player-modelling-and-personalization)
11. [Backend layers and module reference](#11-backend-layers-and-module-reference)
12. [Database schema](#12-database-schema)
13. [Design patterns](#13-design-patterns)
14. [REST API reference](#14-rest-api-reference)
15. [Frontend](#15-frontend)
16. [End-to-end workflows](#16-end-to-end-workflows)
17. [Configuration and security](#17-configuration-and-security)
18. [Scripts and offline tooling](#18-scripts-and-offline-tooling)
19. [Testing](#19-testing)
20. [Honest limitations](#20-honest-limitations)
21. [Roadmap and extension points](#21-roadmap-and-extension-points)

---

## 1. What the project is

**Adaptive Chess Intelligence** is a full-stack, single-process web application in which a human
plays chess against ten progressively stronger AI opponents, every move is graded by an engine,
the platform builds a per-player statistical model of strengths and weaknesses, and that model
both selects lesson recommendations and (at Level 9) steers the AI's own move choices.

Three commitments shape the whole design:

1. **Rules authority is never delegated to ML.** Every move — human, AI, imported, or lesson —
   is validated by [python-chess](https://python-chess.readthedocs.io/). ML models only supply a
   *prior* over legal moves; search and python-chess own legality.
2. **No fabricated numbers.** Model metrics, dataset facts, benchmark results, and skill scores
   are measured from data and labelled with their limits (heuristic WDL, non-Elo benchmark,
   statistical player model). The docs repeatedly say what is *not* claimed.
3. **Everything is reproducible offline.** The dataset audit, baseline training, PyTorch training,
   model re-evaluation, and the level benchmark are all runnable scripts that regenerate their
   reports into `dataset/reports/` and `experiments/`.

At a glance:

| | |
|---|---|
| Frontend | 9 static HTML pages (splash + 8 app pages), vanilla ES modules, hand-written CSS |
| Backend | FastAPI + SQLAlchemy 2.0, layered API → Service → Repository → Models |
| Chess | python-chess rules; custom negamax alpha-beta + quiescence; Stockfish 17.1 UCI adapter |
| ML | 6 dataset-trained move-policy models (5 scikit-learn + 1 PyTorch), 768-feature board encoding |
| Data | `CHESS_DATA.csv`: 2,632,753 rows × 66 columns (409.9 MB) |
| Database | SQLite locally (`chess_intelligence.db`), PostgreSQL-ready via Alembic |
| Tests | 28 backend pytest tests + a Playwright/Chrome browser smoke suite |
| Entry page | Splash page at `/` (`frontend/splash.html`): Sign in, Create account, Continue as guest |


---

## 2. Repository map

```
ML Project - 2/
├── PROJECT_README.md              # ← this document (the only README: quick start + full reference)
├── chess_intelligence.db          # SQLite database file, created on first start (ignored by git)
├── CHESS_DATA.csv                 # 409.9 MB, 2,632,753 rows — the ML dataset (see §5)
├── requirements.txt               # FastAPI, python-chess, SQLAlchemy, sklearn, pandas, …
├── requirements-dev.txt           # pytest, httpx, playwright
├── requirements-torch.txt         # optional: torch>=2.4 (PyTorch level policy)
├── .env.example                   # configuration template (copy to .env)
├── stockfish/stockfish.exe        # Stockfish 17.1 UCI binary (Windows) — optional at runtime
├── trained_models/                # 6 policy artifacts (~48 MB) + metadata.json + pytorch_metrics.json
├── dataset/
│   ├── processed/policy_sample.npz   # cached 39,991-row training sample (X, y, groups)
│   └── reports/                      # DATASET_AUDIT.md + dataset_audit.json
├── experiments/
│   ├── MODEL_COMPARISON.md/.json     # Experiment A: 5 sklearn baselines
│   ├── TORCH_POLICY.md               # Experiment B: PyTorch policy
│   └── LEVEL_BENCHMARK.md/.json      # adjacent-level match results
├── docs/
│   ├── ARCHITECTURE.md            # Mermaid diagrams, patterns, ER, risk register (522 lines)
│   └── ROADMAP.md                 # phase checklist + verification log
├── alembic/                       # 3 revisions: c8c7d36408a5 (initial), f3a1b2c4d5e6 (games.source), a7b3c9d2e4f6 (game clocks)
├── scripts/
│   ├── inspect_dataset.py         # full CSV audit → dataset/reports/
│   ├── train_torch_policy.py      # PyTorch policy training → trained_models/pytorch_policy.pt
│   ├── evaluate_saved_models.py   # re-measure sklearn models; train top-50 gradient boosting
│   └── benchmark_levels.py        # headless adjacent-level matches → experiments/
├── tests/e2e/test_smoke.py        # Playwright/Chrome browser smoke suite
├── backend/
│   ├── main.py                    # FastAPI app: lifespan, CORS, routers, static frontend mount
│   ├── seed.py                    # idempotent seed: 10 levels, 6 categories, 12 validated lessons
│   ├── core/                      # config.py (settings), security.py (bcrypt + JWT)
│   ├── database/session.py        # engine, SessionLocal, get_db dependency, create_tables()
│   ├── models/models.py           # 13 SQLAlchemy tables (see §12)
│   ├── schemas/requests.py        # Pydantic request validation
│   ├── api/                       # 6 routers: auth, games, ai, levels, learning, analytics (+ deps.py)
│   ├── services/                  # game_service, level_service, profile_service, learning_service
│   ├── repositories/              # user / game / level / learning repositories
│   ├── patterns/                  # strategy, command, state, adapter, observer
│   ├── chess_engine/              # evaluation.py, search.py
│   ├── ai/                        # levels.py (factory), player.py (AI context)
│   ├── analytics/move_analysis.py # move grading, tactical tags, WDL estimates
│   ├── machine_learning/          # features.py, policy.py, torch_policy.py, train_models.py
│   └── tests/                     # conftest.py, test_api.py, test_chess.py, test_levels.py
└── frontend/
    ├── splash.html  index.html  game.html  levels.html  learning.html
    ├── analysis.html  progress.html  profile.html  settings.html
    ├── css/                         # style.css (design tokens/layout), dashboard.css,
    │                                # chessboard.css, learning.css, analysis.css, splash.css
    └── js/                          # api.js, layout.js, chessboard.js, prefs.js, auth.js,
                                     # splash.js + 7 page modules (dashboard, game, levels,
                                     # learning, analysis, progress, profile, settings)
```

---

## 3. Technology stack

| Layer | Choice | Why / notes |
|---|---|---|
| Frontend | HTML5, CSS3, vanilla ES modules | No framework by design — zero build step, served directly by FastAPI |
| Web framework | FastAPI (Uvicorn) | Typed request/response via Pydantic; OpenAPI docs at `/docs` |
| Chess rules | python-chess ≥1.11 | Single authority for legality, FEN, SAN, PGN, outcomes |
| Search | Custom negamax + alpha-beta + quiescence (`backend/chess_engine/search.py`) | Deterministic, bounded by time/node limits; no transposition table |
| External engine | Stockfish 17.1 via UCI (`chess.engine.SimpleEngine`), threaded/Hash configured | Behind an adapter; graceful fallback to internal search |
| ML (classical) | scikit-learn: DecisionTree, SGD log-loss, RandomForest, HistGradientBoosting, MLP | All trained on the same 768-feature encoding |
| ML (neural) | PyTorch 2.15 (CPU) MLP 768→512→512→4096 | Optional dependency (`requirements-torch.txt`); app degrades cleanly without it |
| Data | pandas + NumPy streaming ingestion of the 410 MB CSV | Chunked reads; full-file audit in ~308 s |
| ORM / DB | SQLAlchemy 2.0 + Alembic; SQLite default, PostgreSQL-ready | 13 normalized tables; model binaries stay on disk |
| Auth | bcrypt password hashing + HS256 JWT (`PyJWT`) | 7-day tokens; guest accounts supported |
| Tests | pytest + FastAPI `TestClient`; Playwright (system Chrome) | 28 backend tests + 4-step browser smoke suite |

---

## 4. System architecture

One Python process serves everything: FastAPI mounts the API routers and, at `/`, the static
`frontend/` directory. There is no separate frontend server, no queue, and no WebSocket — the
client is **stateless-but-sessionful**: it holds a JWT in `localStorage` and re-fetches
authoritative state from REST responses after every mutation.

```
┌──────────────────────────── Browser (9 static pages incl. splash, ES modules) ───────────────┐
│  splash · index · game · levels · learning · analysis · progress · profile · settings        │
│  api.js (fetch + JWT) · layout.js (sidebar/auth modal) · chessboard.js · prefs.js (observer)  │
└──────────────────────────────────────┬───────────────────────────────────────────────────────┘
                                       │ HTTP/JSON (Bearer JWT)
┌──────────────────────────────────────▼───────────────────────────────────────────────────────┐
│  FastAPI  backend/main.py — lifespan: seed_database() → background policy warm-up thread      │
│ ┌──────────── API layer (backend/api/) ────────────┐  thin routers, auth dep, Pydantic DTOs  │
│ │  auth · games · ai · levels · learning · analytics│                                                     │
│ ├──────────── Service layer (backend/services/) ────┤  business rules, transactions           │
│ │  GameService · LevelService · ProfileService · LearningService                              │
│ ├──────────── Repository layer (backend/repositories/)┤  all SQL lives here                    │
│ ├──────────── Domain models (backend/models/) ──────┤  13 tables (users…training_history)     │
│ └─ Cross-cutting: patterns/ · chess_engine/ · analytics/ · machine_learning/ · ai/            │
└──────┬──────────────────┬──────────────────┬──────────────────────┬──────────────────────────┘
       │ SQLAlchemy       │ python-chess     │ joblib / torch.load  │ UCI subprocess
┌──────▼───────┐  ┌───────▼────────┐  ┌──────▼─────────┐  ┌─────────▼─────────┐
│ SQLite DB    │  │ Board rules,   │  │ trained_models/│  │ stockfish.exe     │
│ chess_       │  │ FEN/SAN/PGN    │  │ 6 artifacts    │  │ (64 MB hash, 1 thr)│
│ intelligence │  └────────────────┘  └────────────────┘  └───────────────────┘
└──────────────┘
```

**Request lifecycle (a played move):** `game.js` posts UCI →
`POST /api/games/{id}/move` (`api/games.py`) → `GameService.play_player_move` verifies turn and
legality against a board rebuilt from stored moves → `_play_and_record` grades the move
(`analytics/move_analysis.py`), executes it via `MoveCommand`, persists `Move` + `MoveAnalysis`
rows → `AIPlayer.choose` picks the AI reply (policy + search, or Stockfish) → graded and recorded
the same way → if the game ended, `LevelService.record_game_result` applies progression rules and
`ProfileService.update_after_game` refreshes the player model → one commit → full authoritative
state JSON returns to the client. See §16 for the full narrative.

**Startup lifecycle:** `lifespan` seeds levels/lessons idempotently, then starts a daemon thread
that loads all six policy artifacts into memory (cold-load can take ~7 s for the Random Forest) so
the first move at each level is not penalized. No training ever runs at startup. On shutdown the
Stockfish process is closed.

---

## 5. The dataset

### 5.1 Shape and encoding

`CHESS_DATA.csv` (409.9 MB, 2,632,753 rows, 66 columns) stores one board position per row:

- Columns `A1`…`H8` (64): the piece on each square before the move. **`0` = empty square**; otherwise
  a two-letter code: **`W*` = White, `L*` = Black** (the file uses “L” for the second side), followed
  by `P N B R Q K`. Valid codes: `0, WP WN WB WR WQ WK, LP LN LB LR LQ LK`.
- `MOVE_FROM`, `MOVE_TO`: algebraic origin/destination squares of the move played from that position.

### 5.2 Measured audit (`scripts/inspect_dataset.py` → `dataset/reports/`)

| Finding | Value |
|---|---|
| Rows / columns | 2,632,753 / 66 |
| Empty or invalid cells | 0 / 0 |
| Invalid `MOVE_FROM` / `MOVE_TO`; same-square moves | 0 / 0 / 0 |
| Moves from an empty origin square | 0 |
| Promotion candidates (destination rank 1 or 8) | 455,263 (17.3%) |
| Exact duplicate rows | 0 |
| Unique board positions | 2,576,511 |
| Rows in repeated positions | 56,242 (max multiplicity 15) |
| Consecutive same-color moves; color switches | 21,814; 2,360,939 |

Every row is structurally clean — the dataset's problems are *missing semantics*, not corruption.

### 5.3 What the dataset does **not** contain (and why it matters)

This is the single most important fact about the ML side of the project:

- **No side-to-move column.** The mover's color can be inferred from the piece on `MOVE_FROM`, but
  feeding that back as an input would leak the label. The models therefore learn a
  board→move *prior* without knowing whose turn it is.
- **No castling rights, en-passant target, halfmove clock, or move number** — none of the FEN state
  beyond piece placement exists.
- **No game IDs, move histories, or results.** There is no win/draw/loss label anywhere in the file,
  so **no value network or win-probability model can be supervised from this data**. The app's WDL
  numbers are an explicit heuristic (§9), and the PyTorch model is a policy net, not a value net.
- **No promotion piece.** A from/to pair cannot distinguish `Q/R/B/N`, so promotion moves are
  excluded from training targets entirely.
- Positions repeat across rows and near-duplicates (one move apart) are indistinguishable without
  game IDs, so leakage control is limited to exact-position grouping (§6.3).

---

## 6. Machine learning: features, models, metrics

### 6.1 Feature encoding (`backend/machine_learning/features.py`)

One shared encoder is used by training *and* inference (no train/serve skew):

- **12 binary planes × 64 squares = 768 features** (`float32`). Planes, in order:
  `WP WN WB WR WQ WK LP LN LB LR LQ LK`. A `1` marks “this piece type/color occupies this square.”
- **Target: 4,096 classes** = `64 × from_square + to_square`. Promotions excluded (see §5.3).
- At inference the model scores all classes, then probabilities are **masked to the legal moves**
  python-chess generates for the current board, keeping the max probability per UCI move. An
  illegal ML suggestion can therefore never reach the board.

### 6.2 The six trained models

Trained on a deterministic sample of **39,991 rows** streamed across the whole file
(`backend/machine_learning/train_models.py`), split **32,069 train / 5,016 validation / 2,906 test**
by exact board-position hash (modulo 10: 0–7 train, 8 validation, 9 test; seed 42). The sample is
cached at `dataset/processed/policy_sample.npz` so re-evaluation and PyTorch training reuse the
identical split.

| Model | Config | Top-1 | Top-3 | Top-5 | Macro F1 | ms/row | Size | Serves level |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Decision Tree | depth 22, `min_samples_leaf=3` | 1.31% | 3.13% | 4.30% | 0.0028 | 0.04 | 854 KB | 1 |
| Logistic Regression | `SGDClassifier(loss="log_loss")`, 25 iter | **3.82%** | **8.50%** | **12.04%** | 0.0107 | 0.12 | 9.6 MB | 2 |
| Random Forest | **compact**: 30 trees, depth 18, leaf ≥5 | 2.37% | 4.96% | 6.37% | 0.0071 | 0.35 | 12.1 MB | 3 |
| Gradient Boosting | HistGB, 8 iter, **top-50 classes only** | 3.13% | 6.50% | 8.74% | 0.0024 | 0.10 | 249 KB | — (see below) |
| sklearn MLP | (256,) hidden, early stopping | 2.96% | 6.71% | 10.19% | 0.0122 | 0.10 | 14.6 MB | 5, 6 |
| **PyTorch MLP** | 768→512→512→4096, dropout 0.15, AdamW, 24 epochs | 2.48% | 6.68% | 8.95% | 0.0110 | 0.08 | 10.5 MB | 7, 8 |

Full per-model records: [`experiments/MODEL_COMPARISON.md`](experiments/MODEL_COMPARISON.md) and
[`experiments/TORCH_POLICY.md`](experiments/TORCH_POLICY.md); machine-readable:
`trained_models/metadata.json`, `experiments/model_comparison.json`.

Two deliberate deployment compromises, both measured rather than hidden:

- **Compact Random Forest.** The original 80-tree/full-depth forest was 65 MB with a ~38 s cold
  load. The 30-tree/depth-18 configuration keeps comparable top-1 at ~12 MB / ~2.5 s load.
- **Gradient Boosting is constrained to the 50 most frequent move classes** (HistGB fits one tree
  per class per iteration; all 1,743 observed labels are undeployable). Its test metrics still count
  every miss on the full 2,906-label test set — and head-to-head play showed its 2.8× prior steered
  depth-2 search into losing lines (§7), so **Level 4 now runs policy-free** while the artifact is
  kept for the experiment record.

Low top-1 percentages (~2–4%) are expected and honest: predicting the exact human move from bare
piece placement — no side-to-move, no history, 40k training rows over mostly-unique positions — is
a hard 4,096-way problem. These numbers measure *imitation of the dataset*, not chess strength;
playing strength comes from search (§8) and, at Level 10, Stockfish.

### 6.3 Inference service (`backend/machine_learning/policy.py`)

`PolicyService` lazy-loads artifacts with a thread-safe cache, serves `.joblib` (scikit-learn) and
`.pt` (PyTorch, via the `predict_proba`-compatible `TorchPolicyModel` adapter in
`torch_policy.py`, loaded with `weights_only=True` and an architecture check) through one interface,
and returns `{}` gracefully when an artifact or PyTorch itself is missing. `LEVEL_MODELS` maps
levels 1–8 to artifacts; levels 9–10 use no policy (adaptive search / Stockfish).

Every training run also writes a `ModelVersion` + `TrainingHistory` row to the database, so the
Profile page's model-history panel and `/api/player/learning/history` show what was trained, on
which split, with which metrics.

### 6.4 Each model in plain words (what it does, and how the app uses it)

All six learned models predict the same thing: given a board position, which move is most likely.
None of them decides legality — python-chess does that — and none of them predicts who will win.
The dataset has no game results, so no win-probability model can be trained from it (see §5.3).

- **Decision Tree (Level 1).** The simplest model. It picks moves from the single most likely
  pattern it learned, with extra randomness added on purpose so a beginner does not face identical
  replies every game. No board search is used at this level.
- **Logistic Regression (Level 2).** Gives a score for every move, then a shallow 1-ply search
  checks the immediate result.
- **Random Forest (Level 3).** Many decision trees voting together, reduced to a compact 30-tree
  version so the model file and loading time stay practical for a web game. Search depth is 2.
- **Gradient Boosting (saved, not served).** Training this type of model needs one tree per move
  class per round, so it was limited to the 50 most common moves to stay usable. In head-to-head
  test games its guidance made Level 4 search choose losing lines, so Level 4 now plays with search
  only and this artifact is kept only as a training record. Its test scores still count every
  missed rare move (see §6.2).
- **MLP, scikit-learn (Levels 5–6).** A small neural network (a network of simple math units that
  learns patterns from examples) trained with scikit-learn. Its move scores guide a 3-ply search
  with quiescence (extra capture-only checking so the engine does not stop in the middle of a tactic).
- **PyTorch MLP (Levels 7–8).** A larger neural network trained with PyTorch on CPU. Same role as
  the MLP above, with deeper search (Level 7: depth 3; Level 8: depth 4) and less added randomness.
- **Classical search (all levels, and every move grade).** `backend/chess_engine/` evaluates
  positions with material values, piece-square tables, bishop-pair and rook-file bonuses, then
  searches with negamax + alpha-beta pruning and quiescence. This search, not the learned models,
  is what makes moves tactically sound at Levels 4–9. Every played move is also graded by this
  search (§9).
- **Statistical player model (Level 9, and lesson advice).** Not a neural network. See §10 and §10.1.
- **Stockfish (Level 10).** The external Stockfish 17.1 program, called through its text control
  protocol (UCI) when `stockfish/stockfish.exe` is present. If it is absent or fails, Level 10
  falls back to the built-in deep search, and the health check at `/api/health` reports
  `stockfish_available` as true or false.
- **Level progression is not a model.** Winning a level unlocks the next one. A draw or a loss
  records the attempt but does not unlock it. These are rules enforced by the server
  (`backend/services/level_service.py`), not predictions, and the levels are configurations to test
  against — not Elo ratings (Elo is a rating system used to compare player strength).

Model files live in `trained_models/` (`.joblib` for scikit-learn, `.pt` for PyTorch). The database
stores only their metadata and training history (`model_versions`, `training_history` tables), never
the binaries. Models load lazily on first use and are warmed in a background thread after startup;
training never runs at startup.

---

## 7. The ten AI levels

Levels are immutable `LevelConfig` dataclasses (Strategy pattern + Factory, §13) in
`backend/ai/levels.py`. `AIPlayer.choose` (`backend/ai/player.py`) is the context that combines, per
config: policy prior → move ordering; depth/time/node budgets; root-move noise (seeded by
SHA-256 of FEN+ply+level, so results are reproducible across processes — Python's salted `hash()`
is deliberately avoided); and Level 9's adaptive bias.

| Lv | Name | Algorithm (served) | Policy | Depth | Quiesc. | Noise* | Time | Nodes |
|---:|---|---|---|---:|:-:|---:|---:|---:|
| 1 | First Steps | Decision Tree policy, policy-only | DT | 0 | – | 0.65 | 0.3 s | 1k |
| 2 | Opening Principles | Logistic Regression + 1-ply search | LR | 1 | – | 0.45 | 0.5 s | 3k |
| 3 | The Ensemble | Random Forest + alpha-beta | RF | 2 | – | 0.32 | 0.8 s | 8k |
| 4 | Rising Pressure | Alpha-beta + quiescence (**policy-free**) | — | 3 | ✓ | 0.22 | 1.0 s | 12k |
| 5 | Pattern Recognition | MLP policy + alpha-beta | sklearn MLP | 3 | ✓ | 0.15 | 1.2 s | 20k |
| 6 | Tactical Awareness | MLP + tactical/positional search | sklearn MLP | 3 | ✓ | 0.10 | 1.4 s | 25k |
| 7 | The Strategist | **PyTorch policy** + minimax/alpha-beta | PyTorch | 3 | ✓ | 0.06 | 1.6 s | 35k |
| 8 | Deep Calculation | PyTorch policy + deep search + quiescence | PyTorch | 4 | ✓ | 0.03 | 2.0 s | 45k |
| 9 | The Profiler | Statistical player model + adaptive search | — | 4 | ✓ | 0.00 | 2.4 s | 55k |
| 10 | Grandmaster | Stockfish UCI (depth+8); deep alpha-beta fallback | — | 5† | ✓ | 0.00 | 2.8 s | 70k |

\* `randomness`: ±180 cp root noise scaled by this value (and, at Level 1, temperature-style
sampling from the top-5 policy candidates). †Level 10's fallback depth; Stockfish is asked for
depth 13 (config depth + 8) within its time limit.

**How a level chooses a move:** Level 1 samples from the DT prior's top window (with a
`randomness/2` chance of a uniformly random legal move). Levels 2–8 run negamax search with the
policy biasing ordering. Level 9 additionally adds a root bias from the player model: if the
player's measured defense < 60 it favors checks; if tactics < 60 it favors captures of valuable
pieces (§10). Level 10 calls Stockfish and only falls back to depth-5 alpha-beta if the binary is
absent or errors.

**Progression rule (transparent, enforced server-side):** a level is *completed* only by **winning**
a game at it; draws and losses record attempts but do not unlock the next level. Level 1 starts
`available`, others `locked`; replaying a completed level is allowed.

**Measured strength (`scripts/benchmark_levels.py`):** adjacent-level headless matches, 2 games per
pair (colors alternated), 80-ply cap adjudicated by static evaluation, 0.35 s search cap. The
higher level is favored in 8 of 9 pairs (scores 1.00, 1.00, **0.00**, 0.50, 0.50, 0.50, 0.50, 1.00,
1.00). The L3-vs-L4 inversion is real in this protocol — deterministic engines from one starting
position measure a single opening line, so the ordering is documented as *unverified* pending a
varied-start match set. The benchmark is explicitly **not an Elo rating**. Full report:
[`experiments/LEVEL_BENCHMARK.md`](experiments/LEVEL_BENCHMARK.md).

---

## 8. Chess engine: evaluation and search

### 8.1 Static evaluation (`backend/chess_engine/evaluation.py`)

Centipawns from White's perspective: material (P=100, N=320, B=330, R=500, Q=900) + piece-square
tables for every piece (king uses a middlegame table, switching to an endgame table when non-king
material < 1400) + bishop-pair bonus (±30) + rook-on-open-file bonus (±8). Checkmate returns
±100,000; drawn positions 0. `evaluate_for_turn` flips the sign for negamax use. This is a readable
classical evaluator — fast and transparent, not Stockfish-grade.

### 8.2 Search (`backend/chess_engine/search.py`)

A deterministic negamax with alpha-beta pruning:

- **Iterative deepening** 1→target depth, keeping the last fully completed depth's best move/PV if
  time or node budget aborts a deeper iteration.
- **Quiescence search** (optional per level): stand-pat cutoff, captures/promotions only, ordered
  by MVV-LVA, depth-capped at 4 — this is what prevents horizon-effect blunders at Levels 4+.
- **Move ordering** matters most for alpha-beta efficiency: captures (MVV-LVA) → promotions →
  checks → **policy probability × 500,000** → centrality tie-breaker. The ML prior thus prunes the
  tree instead of picking the move.
- Root search accepts an optional `root_bias` per move (Level 9 adaptation, randomness noise) while
  reporting *unbiased* root scores — analysis stays honest even when play is deliberately weakened.
- Hard bounds: `time_limit` (checked every 1024 nodes) and `node_limit` raise an internal abort
  exception; mate scores discount by ply so faster mates are preferred.

The same `SearchEngine` grades every played move (§9) and powers the `/api/ai/analyze` endpoint
(depth 3, 1.2 s), so gameplay, analysis, and lessons all share one definition of “best.”

---

## 9. Move analysis and quality grading

`backend/analytics/move_analysis.py` runs before and after each move at a bounded depth (default 2,
0.45 s, 22k nodes during play) and derives:

- **Centipawn loss** = best achievable score − score after the played move (mover's perspective),
  with mate-aware adjustments (throwing away a forced mate costs ≥900 cp; being already lost is not
  charged as a blunder).
- **Quality labels** from cp-loss thresholds — `Best ≤10, Excellent ≤30, Good ≤60, Inaccuracy ≤100,
  Mistake ≤200, Blunder ≤10000` — plus evidence-based special labels:
  *Great* (best move, ≥120 cp clear of every alternative), *Brilliant* (best move with a sound
  sacrifice tag while winning ≥150 cp), *Missed Win* (was ≥250 cp, now <100, lost ≥150),
  *Blind Spot* (blunder where the opponent's reply is an obvious capture or check), and forced-move
  protection (only legal move can't be graded below Good).
- **Tactical tags** detected structurally from the before/after boards: `check`, `capture`,
  `promotion`, `castling`, `checkmate`, `double_check`, `discovered_check`, `fork`, `pin`,
  `skewer`, `sacrifice`, `back_rank_pressure`.
- **WDL estimates** via a documented logistic/Gaussian mapping of the evaluation (mate → 99.5%),
  normalized to sum to 1.0. This is a **heuristic display estimate, not a calibrated probability** —
  the dataset has no outcomes to calibrate against (§5.3), and the API/UI say so.
- A one-line **explanation** naming the stronger move and any tactical notes.

Results persist per move (`Move.quality/cp_loss/eval_cp` + a `MoveAnalysis` row with best move,
tags, WDL, explanation) and drive the game page's eval bar/history chart, the Analysis page, the
Progress dashboards, and the player model.

---

## 10. Player modelling and personalization

`backend/services/profile_service.py` updates a transparent **statistical player model** (stored as
JSON in `PlayerProfile.behavior`) after every completed *played* game:

- Per-move features aggregated from stored analyses: average centipawn loss overall and by phase
  (opening ≤ move 10; endgame when non-king material < 2200; else middlegame), blunder/mistake
  rates, quality and tactical-tag counts, opening SAN history (last 100), in-check losses, and an
  aggression rate (checks/captures per player move).
- **Six bounded 0–100 skills** derived by documented formulas, e.g.
  `tactics = 100 − 100·blunder_rate − 25·mistake_rate`,
  `defense = 100 − avg_cpl_in_check/10`, `openings = 100 − opening_cpl/8`.
- Lesson attempts additionally maintain per-category skill rows (`PlayerSkillStats`).

That model is consumed in three places: **Level 9's adaptive bias** (§7), **lesson
recommendations** (weakest measured skills → earliest unpassed lesson in that category, with the
reason shown to the user), and the **Profile/Progress dashboards**. It is deliberately *not*
labelled a neural network — the interface (`ProfileService.update_after_game`) exists so a learned
estimator can replace the formulas later without touching callers. Skill scores are heuristics over
measured move quality, **not Elo ratings**, and the API returns a `note` saying exactly that.

### 10.1 How the AI learns your moves, step by step

Two different learning systems exist in this project. Keep them apart:

1. **The six policy models** (§6) learn from the dataset `CHESS_DATA.csv` only. Nobody trains them
   during a game. They learn offline, once, from 39,991 sampled positions. At play time they only
   guess which move a human probably plays in a position.
2. **The player model** (this section) learns from *you*, after each finished game. This is the
   learning that changes the opponent. It is plain counting and simple formulas — no neural
   network, no training loop.

The player-model steps, exactly as the code does them (`backend/services/profile_service.py`, called
from `backend/services/game_service.py` when a game ends — mate, draw, or resign):

1. The server rebuilds your board move by move from the stored moves of that one finished game.
2. For each of *your* moves only (AI moves are skipped for the statistics, but they still advance
   the board), it reads the saved move grade: centipawn loss, quality label (Best, Mistake, Blunder, …),
   and tactical tags.
3. It counts, for that game: average centipawn loss; blunder + blind-spot rate; mistake +
   inaccuracy rate; the average loss in the opening (first 10 full moves), middlegame, and endgame
   (total non-king material below 2,200 counts as endgame); the average loss on moves made while
   your king was under attack; how often your moves were captures, checks, or checkmates (the
   aggressive share); and your opening moves in SAN text (see Glossary).
4. It turns those counts into six skill scores from 0 to 100 with fixed formulas. Bad averages lower
   the score. Examples: defence = 100 − (average loss under attack ÷ 10); tactics = 100 −
   (blunder rate × 100) − (mistake rate × 25); openings and endgames = 100 − (phase average loss ÷ 8).
   All scores are clamped (held) to the 0–100 range.
5. The result is merged into one JSON value on your profile row (`player_profiles.behavior`):
   `games_analyzed`, `avg_centipawn_loss`, blunder/mistake rates, quality and tag counts, the last
   100 opening moves, phase losses, the six skills, and `style.aggression`. Lesson attempts are
   *not* part of this value; they live in their own tables and are read separately (§12).

How the learned model is then used:

- **Level 9 (The Profiler) only.** Before the search chooses a move, `AIPlayer._adaptive_bias`
  (`backend/ai/player.py`) adds a small score bonus to moves that attack your weak measured area:
  checks get a bonus when your defence score is below 60, and captures get a bonus (scaled by the
  captured piece value) when your tactics score is below 60. Levels 1–8 and 10 never read the player
  model. If you have played fewer than 3 games, the bonus is 0 — the AI does not pretend to know you yet.
- **Lesson recommendations.** `LearningService.recommendations`
  (`backend/services/learning_service.py`) sorts the six skill areas from lowest to highest and
  offers an unfinished Beginner lesson from your weakest area first (up to 4 suggestions), with the
  reason shown. Lesson scores from the exercise board also update `player_skill_stats` separately.
- **Progress and profile pages.** The same JSON feeds the skills chart, phase centipawn-loss trend,
  and most-common-mistake summary.

Honest limits: the model only updates after a *finished* game (wins, losses, draws, resigns) and
only from that game's graded moves. It does not adjust mid-game, it does not store your clock habits,
and opening history is capped at the last 100 moves. It is descriptive counting, not machine learning
in the training sense.

---

## 11. Backend layers and module reference

The backend follows a strict layering: **API → Service → Repository → Models**, with pure domain
services (engine, analytics, ML) called by services. Routers never run SQL; repositories never
decide business rules.

### 11.1 Entry point, core, database

| File | Role |
|---|---|
| `backend/main.py` | App factory: lifespan (seed → warm-up thread → Stockfish close), CORS, 6 routers, `/api/health`, static frontend mount at `/` |
| `backend/core/config.py` | Pydantic `Settings` from `.env`: secret key, DB URL (SQLite default), Stockfish path/limits, CORS origins, model dir, `warm_models` |
| `backend/core/security.py` | bcrypt hashing (explicit 72-byte truncation) + HS256 JWT create/decode (7-day expiry) |
| `backend/database/session.py` | SQLAlchemy engine (`pool_pre_ping`, SQLite `check_same_thread=False`), `SessionLocal`, per-request `get_db`, `create_tables()` |
| `backend/seed.py` | Idempotent seeding of 10 level definitions from `LevelFactory`, 6 lesson categories, 12 lessons — every lesson FEN/SAN/UCI line is replayed through python-chess and startup fails loudly on an illegal line |

### 11.2 API layer (`backend/api/`)

| File | Endpoints (all under `/api`) |
|---|---|
| `deps.py` | `get_current_user` (HTTPBearer → JWT → user or 401), `user_payload` serializer |
| `auth.py` | `POST /auth/register`, `POST /auth/login`, `POST /auth/guest`, `GET /auth/profile` |
| `games.py` | `GET/POST /games`, `GET /games/{id}`, `POST …/move`, `…/undo`, `…/redo`, `…/restart`, `…/resign`, `GET …/analysis`, `GET …/pgn` |
| `ai.py` | `GET /ai/difficulty`, `POST /ai/choose-move`, `POST /ai/analyze` (FEN validated with `board.is_valid()`) |
| `levels.py` | `GET /levels`, `GET /levels/progress` (merges factory configs with per-user progress) |
| `learning.py` | `GET /lessons/categories`, `GET /lessons`, `GET /lessons/{slug}`, `POST /lessons/{slug}/attempt`, `GET /learning/recommendations`, `GET /learning/progress` |
| `analytics.py` | `GET /analytics/overview`, `/move-quality`, `/timeline`, `/skills`, `/player/behavior`, `/player/learning/history` — every number aggregated from persisted rows |

Request DTOs (`backend/schemas/requests.py`) validate at the boundary: email/username rules,
level ∈ 1–10, UCI length 4–5, promotion ∈ {q,r,b,n}, lesson moves ≤ 12.

### 11.3 Service layer (`backend/services/`)

| File | Responsibilities |
|---|---|
| `game_service.py` | The transactional core: game creation (unlock check; you may play as White or as Black — as Black the AI plays White and makes the opening move), move play + AI orchestration, undo/redo, restart, resign, clocks (`white_ms`/`black_ms`), state serialization, grading via `_play_and_record`. Domain errors carry HTTP codes (`GameNotFound` 404, `IllegalMove` 422, `GameFinished` 409, `LevelLocked` 403). Boards are always rebuilt and re-validated from stored UCI moves |
| `level_service.py` | Progression rules: win completes + unlocks next; draw/loss only record attempts; profile totals |
| `profile_service.py` | Player-model update (§10) |
| `learning_service.py` | Academy reads, demonstration replay, server-side attempt scoring (legality + correct-prefix scoring against the stored UCI solution), progress, recommendations |

### 11.4 Repository layer (`backend/repositories/`)

One class per aggregate — `UserRepository`, `GameRepository` (eager-loads moves+analyses,
user-scoped), `LevelRepository` (`ensure_progress` lazily materializes the 10 progress rows),
`LearningRepository` (categories/lessons/attempts/skills). Services depend on these interfaces, so
queries can be optimized or swapped without touching business logic.

---

## 12. Database schema

13 application tables (`backend/models/models.py`), created by Alembic revision `c8c7d36408a5`;
`f3a1b2c4d5e6` adds `games.source` (`"ai"` | `"pgn"`, default `"ai"`, indexed); `a7b3c9d2e4f6` adds the
game clocks `games.white_ms` / `games.black_ms`. SQLite locally; the same models run on PostgreSQL
via `DATABASE_URL`. With Alembic's own `alembic_version` table a migrated database holds 14 tables.

| Table | Purpose / key fields |
|---|---|
| `users` | id, unique email/username, bcrypt hash, `is_guest` |
| `player_profiles` | 1:1 with user; level progress counters, `behavior` JSON (player model) |
| `levels` | Seeded definitions: slug, title, algorithm, description, config JSON, sort order |
| `level_progress` | Per user×level (unique): status locked/available/completed, W/L/D, attempts, timestamps |
| `games` | UUID id, user, level, `source`, player color (`white`/`black`), status (State pattern names), result, PGN text, current FEN, redo stack JSON, AI thinking ms, elapsed clocks `white_ms`/`black_ms` |
| `moves` | Per game+ply (unique): SAN/UCI, FEN before/after, side, `is_player_move`, quality, cp_loss, eval_cp |
| `move_analysis` | 1:1 with move: best UCI/evals, cp loss, quality, tactical tags JSON, WDL JSON, explanation |
| `lesson_categories` | 6 seeded tracks (attacking, defensive, tactics, openings, endgames, strategy) |
| `lessons` | 12 seeded lessons: demo FEN + SAN line, practice FEN + UCI solution, concept/explanation/alternatives |
| `lesson_attempts` | User×lesson submissions: score, passed, answers JSON |
| `player_skill_stats` | Per user×category (unique): attempts, passes, best score |
| `model_versions` / `training_history` | ML registry: artifact path, metrics JSON; run dataset/split sizes and params |

Integrity rules worth noting: deleting a user cascades to profile/games/progress/attempts/skills;
deleting a game cascades to moves and their analyses; `(game_id, ply)` and `(user_id, level_id)`
uniques make duplicate recording impossible at the DB level.

### 12.1 Sign-in and sign-up database (accounts)

Accounts are stored in the same relational database as games and lessons. The default is a local
SQLite file; PostgreSQL works through the same settings value (§17, §22.1 step 2).

Where it lives:

- Engine and sessions: `backend/database/session.py` (`Base`, the SQLAlchemy engine, and the
  per-request `get_db` dependency). Table definitions: `backend/models/models.py`. All user SQL
  goes through `backend/repositories/user_repository.py`; the API layer (`backend/api/auth.py`)
  and the token check (`backend/api/deps.py`) sit above it.
- Default connection string in code: `sqlite:///<project-root>/chess_intelligence.db`
  (`backend/core/config.py`); `.env.example` shows `sqlite:///./chess_intelligence.db`. To use
  PostgreSQL instead, set `DATABASE_URL=postgresql+psycopg://user:password@host:5432/chess_intelligence`
  in `.env`, install the PostgreSQL driver already listed in `requirements.txt`, and run
  `alembic upgrade head`.
- Tables are also auto-created at startup in development (`seed_database()` calls
  `create_tables()`), and `python -m backend.seed` can be run by hand. Migrations live in
  `alembic/versions/` (initial schema, then `games.source`, then game clocks). The SQLite data
  file and test database files are ignored by git (`*.db` in `.gitignore`); database code under
  `backend/database/` is normal tracked source.

The `users` table (one row per account, guest or registered):

| Column | Meaning |
|---|---|
| `id` | Integer primary key |
| `email` | Unique, indexed. Stored lower-cased and trimmed. Sign-up is rejected with HTTP 409 if the email already exists |
| `username` | Unique, indexed. Sign-up is rejected with HTTP 409 if the name is taken |
| `hashed_password` | bcrypt hash of the password — the plain password is never stored. Passwords must be at least 8 characters (sign-up returns HTTP 422 otherwise) |
| `is_guest` | True for automatically created guest sessions, false for registered accounts |
| `created_at` | Account creation time (UTC) |

Related tables for an account: `player_profiles` (one-to-one with `users`; display name,
current/highest level, win/loss/draw totals, and the JSON `behavior` player model), `games`,
`level_progress`, `lesson_attempts`, and `player_skill_stats`. Deleting a user cascades to their
profile, games, progress, attempts, and skills. Every game, lesson, and analytics query is scoped
to the signed-in user's id, so one account cannot read another account's records (an unknown game
id returns HTTP 404, not another player's game).

Sign-in flow:

| Step | What happens |
|---|---|
| Sign up | `POST /api/auth/register` with email, username, password. The server checks for duplicate email/username (HTTP 409), hashes the password with bcrypt, creates the `users` row plus its `player_profiles` row plus the 10 level-progress rows, and returns a token. The browser forms are **Create account** on the splash page (`frontend/splash.html` + `frontend/js/splash.js`) and in the sign-in modal (`frontend/js/layout.js`). |
| Sign in | The splash page calls `POST /api/auth/login` with email and password. Unknown email and wrong password both return the same HTTP 401 message. Level progress rows are ensured, then a token is returned. |
| Guest | `POST /api/auth/guest` creates a throwaway account (`guest-…@local.invalid`, `is_guest` true) when the visitor clicks **Continue as guest** on the splash page. The token is kept in browser local storage. |
| Token | A JWT (HS256, signed with `SECRET_KEY`) carrying the user id, valid 7 days by default (`ACCESS_TOKEN_EXPIRE_MINUTES=10080`). The page sends it as `Authorization: Bearer …`. `backend/api/deps.py` verifies it on protected endpoints and returns HTTP 401 when it is missing, expired, or for a deleted user. `GET /api/auth/profile` returns the current account plus profile summary. |
| Sign out | Browser-side only (the token is discarded). There is no server-side token list, so a token stays valid until it expires — treat tokens like passwords and keep `SECRET_KEY` secret and long. |

Set a strong `SECRET_KEY` in `.env` before any shared deployment; the built-in development default
must not be used outside local testing. Password hashing and token helpers live in
`backend/core/security.py`.

Tests: the suite creates a temporary SQLite file in the system temp folder
(`backend/tests/conftest.py`) and deletes it after the run. Tests never touch your real database.
`backend/tests/test_api.py` covers guest sessions, sign-up then sign-in then profile, duplicate
sign-up rejection, wrong-password rejection, and protected endpoints returning HTTP 401 without a token.

---

## 13. Design patterns

Patterns are used where they solve a real seam, not decoratively. (`backend/patterns/` plus two in situ.)

| Pattern | Where | Problem it solves |
|---|---|---|
| **Factory** | `LevelFactory.get/all` (`backend/ai/levels.py`) | One registry creates the 10 immutable level configs; API, seeding, benchmark, and AI all consume it |
| **Strategy** | `LevelConfig` + `MoveStrategy`/`AIPlayer` (`backend/patterns/strategy.py`, `ai/player.py`) | The context invokes a configured strategy (policy-only, search, adaptive, Stockfish) without branching on level numbers at call sites |
| **Command** | `MoveCommand` (`backend/patterns/command.py`) | Board mutation is an explicit, legality-checked, undoable object (snapshot-restore undo, safe after redo sequences); used in `_play_and_record` |
| **State** | `GameState` (`backend/patterns/state.py`) | Authoritative transition table: `in_progress → {in_progress, white_win, black_win, draw, abandoned}`; terminal states are absorbing, so a finished game can never be silently reactivated |
| **Adapter** | `StockfishAdapter` (`backend/patterns/adapter.py`) | The UCI subprocess is hidden behind `analyse/choose_move/available`; locked to 1 thread/64 MB hash under a lock, fails closed to internal search and never poisons the app |
| **Repository** | `backend/repositories/*` | All persistence behind per-aggregate interfaces (§11.4) |
| **Service Layer** | `backend/services/*` | Business rules/transactions separated from transport and SQL (§11.3) |
| **Observer** | Backend `EventBus` (`patterns/observer.py`, `GameCompletedEvent`) + frontend `subscribePrefs` (`frontend/js/prefs.js`) | Backend: pub/sub seam for completed-game analytics. Frontend: preference changes broadcast to every live `ChessBoard` (settings preview updates instantly) and, on the backend, the completed-game hook that refreshes personalization |

Supporting (non-GoF) structure: dependency inversion via FastAPI dependencies (`get_db`,
`get_current_user`), DTO validation at the boundary (Pydantic), and fail-fast seed validation.

The game-state column stores *State-pattern names* (`in_progress`, `white_win`, …), and undo/redo
semantics are implemented on top of the persisted move list plus a JSON `redo_stack` on the game
row — undo removes the AI reply *and* the player's preceding move as one turn, then pushes the pair
for redo.

---

## 14. REST API reference

Base URL: the same origin (frontend is served by the app). Auth: `Authorization: Bearer <JWT>` on
everything except register/login/guest/health. Errors: `{ "detail": "..." }` with 400/401/403/404/
409/422 semantics from the service layer.

**Auth** — `POST /api/auth/register {email, username, password}` → 201 `{access_token, token_type,
user}` · `POST /api/auth/login` · `POST /api/auth/guest` (creates a disposable account) ·
`GET /api/auth/profile`.

**Games** — `GET /api/games?limit=` (summaries incl. `source`) · `POST /api/games {level,
player_color}` → 201 full state. Play as White (you move first) or Black (`player_color: "black"`:
the AI plays White and makes the opening move at creation, then it is your turn; the board is
oriented to your colour) · `GET /api/games/{id}` (full state: FEN, turn, legal moves with
SAN/promotion, moves with analyses, eval history, `can_undo/can_redo`, elapsed clocks
`white_ms`/`black_ms`, termination, Stockfish flag) ·
`POST /api/games/{id}/move {uci, promotion?}` (plays the move *and* the AI reply atomically) ·
`POST …/undo` / `…/redo` / `…/restart` · `POST …/resign` (confirm in the UI; ends the game now,
records a loss for your colour, stops both clocks; HTTP 409 if already finished) ·
`GET …/analysis` (eval history, quality counts, average CPL) ·
`GET …/pgn` (PGN download, `application/x-chess-pgn`).

**AI** — `GET /api/ai/difficulty` (level table + which model files exist + Stockfish flag) ·
`POST /api/ai/choose-move {fen, level}` (stateless move choice) · `POST /api/ai/analyze {fen,
level}` (depth-3 search best move/eval/mate, heuristic WDL, top-5 policy candidates). Invalid or
finished FENs → 422.

**Levels** — `GET /api/levels` (merged config + your status/W-L-D + pass rule) ·
`GET /api/levels/progress`.

**Learning** — `GET /api/lessons/categories` · `GET /api/lessons?category=` ·
`GET /api/lessons/{slug}` (concept, replayed demonstration steps with FENs, practice position +
legal moves, best score) · `POST /api/lessons/{slug}/attempt {moves:[uci…]}` (server replays every
move for legality, scores the correct prefix, updates skill stats) ·
`GET /api/learning/recommendations` · `GET /api/learning/progress`.

**Analytics / player** — `GET /api/analytics/overview` (totals, win rate, recent games) ·
`/move-quality` (distribution, tags, blunders) · `/timeline` (per-game CPL trend + lesson history) ·
`/skills` (six skills with `measured` flags + phase CPL) · `GET /api/player/behavior` (raw player
model JSON) · `GET /api/player/learning/history` (model versions + training runs).

**Health** — `GET /api/health` → `{status, app, environment, stockfish_available, database}`.

> Interactive OpenAPI/Swagger UI is served by FastAPI at `/docs` when the server is running.

---

## 15. Frontend

Vanilla ES modules, no build step. Every page calls `initLayout()` (`frontend/js/layout.js`),
which ensures a session (validates the stored JWT, else auto-creates a guest), renders the sidebar/
topbar/auth modal, shows the Stockfish status pill, and gives the page its user. `api.js` is the
single fetch wrapper (JWT injection, 401 → session clear, `ApiError` with server detail, plus
`escapeHtml`, `formatDate`, toasts, quality classes). `prefs.js` holds display preferences in
`localStorage` and broadcasts changes via the Observer pattern. `chessboard.js` is a reusable
FEN-rendering board component: click-to-select with server-supplied legal targets, capture/move
dots, last-move and check highlighting, promotion picker overlay, orientation flip, coordinates.

| Page | File(s) | What it does |
|---|---|---|
| Splash (entry) | `splash.html` + `splash.js` + `splash.css` | Landing at `/`: Sign in, Create account, and Continue as guest; sign-in calls `POST /api/auth/login`, guest calls `POST /api/auth/guest` (§12.1) |
| Dashboard | `index.html` + `dashboard.js` | Stat cards (games, win rate, avg CPL, academy), 10-node level rail, skill snapshot, recent games, recommendations |
| Play | `game.html` + `game.js` | Full game screen: board, captured pieces, move list with quality dots, eval bar + WDL + SVG eval chart, candidate chips (from `/ai/analyze`), undo/redo/restart/flip/PGN export, Resign (with confirm + result modal), elapsed clocks that count up only for the side to move, game-over modal with unlock notice |
| AI Levels | `levels.html` + `levels.js` | 10 level cards with algorithm/depth/policy tags, your W-L-D per level, resume-or-begin, engine status |
| Learning Academy | `learning.html` + `learning.js` | Category tracks, filters, recommendations, lesson view with concept, step-through demonstration board, practice board, solution reveal, attempt submission |
| Analysis | `analysis.html` + `analysis.js` | Per-game review: quality distribution, CPL, tactical tags, move-by-move grading with best-move explanations; PGN games labelled review-only |
| Progress | `progress.html` + `progress.js` | Skill bars, per-phase CPL, CPL-over-time SVG chart, lesson progress by category |
| Profile | `profile.html` + `profile.js` | Identity, behavioral-model summary (opening frequencies, tags, quality mix), model-training history |
| Settings | `settings.html` + `settings.js` | Board theme (sage/walnut/slate), coordinates/animations toggles with **live board preview**, account panel, system status incl. link to `/docs` |

Styling: `frontend/css/style.css` defines design tokens (dark palette, gold accent, Inter/Playfair
type, radii/shadows) plus layout; `dashboard.css`, `chessboard.css`, `learning.css`,
`analysis.css`, `splash.css` are page-scoped. Board themes switch via a `data-board-theme` attribute. All
user/API text is escaped before insertion (`escapeHtml`) — the UI never trusts server strings as HTML.

---

## 16. End-to-end workflows

### 16.1 Playing a move (the hot path)

1. Player clicks a legal target on `game.js`'s board (targets come from the last state response —
   the client cannot offer an illegal move, and the server re-checks anyway).
2. `POST /api/games/{id}/move` → `GameService.play_player_move`: loads the game, rebuilds the board
   from stored UCIs (validating every step), checks it is the player's turn (White or Black, by `player_color`) and move ∈ legal moves (422 otherwise,
   no mutation).
3. `_play_and_record` grades the move (pre/post search, §9), executes it through `MoveCommand`,
   appends `Move` + `MoveAnalysis`, regenerates PGN.
4. If the game isn't over, `AIPlayer.choose` runs for the game's level with the player's behavior
   JSON: policy prior (levels 1–8) → search with ordering/noise/adaptive bias, or Stockfish at
   Level 10. The returned move is re-validated against legal moves before recording.
5. If either move ended the game, `_finish_if_over` transitions state (State pattern), records the
   level result (unlock rule), and updates the player model. One `commit` persists the whole turn;
   the client re-renders from the returned authoritative state and refreshes analysis candidates.

### 16.2 Completing a game → personalization loop

Game end (checkmate/stalemate/draw claims detected by python-chess `outcome(claim_draw=True)`)
triggers, in the same transaction: `LevelService.record_game_result` (win → complete + unlock next;
profile totals) and `ProfileService.update_after_game` (rebuild behavior JSON from all stored
move analyses). From then on, Level 9's root bias and the lesson recommender read that model —
so every completed game measurably changes future opponents and recommendations.

### 16.3 Side choice, clocks, and resign

On the Levels page, choose Play as White or Black before you start. As White you move first. As
Black the AI plays White and makes the opening move when the game is created
(`POST /api/games` with `player_color: "black"`), then it is your turn; the board is oriented to
your chosen colour (the flip button still works). Each player strip shows an elapsed clock (`m:ss`)
that counts up only for the side to move: it starts and stops automatically after every move,
switches sides when the turn changes, and stops at game over. Elapsed values are stored on the
game as `white_ms` / `black_ms`. The Resign button asks for confirmation, then
`POST /api/games/{id}/resign` ends the game instantly, records a loss against the AI's colour,
stops both clocks, and shows the result modal; resigning a finished game is rejected (HTTP 409).

### 16.4 Lesson attempt

Lessons are interactive: the exercise board accepts clicks or a typed move (for example `a1a8`),
the Hint button gives two levels of clue (first the piece, then the destination square) and hint
use and mistakes are counted beside the exercise, the guided demonstration board offers Previous,
Next, and Play all controls, and the concept panel lists key points and how to use the lesson.
After a correct solution the Next lesson button opens the following lesson.

The lesson page loads a server-replayed demonstration (each SAN step re-parsed, FEN-after computed
server-side) and a practice position with its legal moves. On submit, `LearningService` replays the
submitted UCIs on a fresh board (illegal → 422), scores the correct prefix against the stored
solution, records a `LessonAttempt`, and updates the category skill row. Passing requires the full
solution; the correct prefix earned is always reported honestly.

### 16.5 Offline ML pipeline

`scripts/inspect_dataset.py` (full audit, ~308 s) → `python -m backend.machine_learning.train_models
--sample-size 40000` (streams/validates/samples the CSV, writes the `.npz`, trains 5 sklearn models,
writes artifacts + `metadata.json` + `MODEL_COMPARISON.md`, registers runs in the DB) →
`scripts/evaluate_saved_models.py` (re-measures with corrected label mapping; trains top-50 GB) →
`scripts/train_torch_policy.py` (24 epochs on the same split → `pytorch_policy.pt`, metrics, DB rows)
→ restart server (background warm-up loads everything). `scripts/benchmark_levels.py` plays the
adjacent-level matches. See §18.

---

## 17. Configuration and security

**Configuration** (`backend/core/config.py`, `.env` — see `.env.example`): `SECRET_KEY` (dev default
must be replaced in production), token TTL (default 7 days), `DATABASE_URL` (SQLite default;
PostgreSQL example in the template), `STOCKFISH_PATH/TIME_LIMIT/DEPTH`, `WARM_MODELS`, CORS origins.

**Security measures in place:** bcrypt password hashing; HS256 JWT Bearer auth with per-request user
re-validation; every game/lesson/analytics query scoped by `user_id` (ownership isolation is
tested); Pydantic input bounds; FEN validity checks on AI endpoints; HTML escaping throughout the
frontend; single-threaded, lock-guarded engine access; `weights_only=True` model loading.

**Known hardening gaps (honest):** the dev `SECRET_KEY` default, no rate limiting, no HTTPS/cookie/
CSRF story (Bearer-in-localStorage is a deliberate local-dev tradeoff), weak email validation
(structural only), and SQLite concurrency limits. Treat this as a development system, not a
production deployment. The full security notes are in §22.3 below; see also the risk register in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## 18. Scripts and offline tooling

| Script | Command | Effect |
|---|---|---|
| Dataset audit | `.venv/Scripts/python.exe scripts/inspect_dataset.py` | Streams all 2.63M rows; writes `dataset/reports/dataset_audit.json` + `DATASET_AUDIT.md` |
| Baseline training | `.venv/Scripts/python.exe -m backend.machine_learning.train_models --sample-size 40000` (code default is 60000) | Builds the grouped sample, trains DT/LR/RF/GB/MLP, writes `trained_models/*.joblib`, `metadata.json`, `experiments/MODEL_COMPARISON.*`, DB registry rows |
| Re-evaluation | `.venv/Scripts/python.exe scripts/evaluate_saved_models.py` | Re-measures saved models on the cached split; (re)trains top-50 gradient boosting |
| PyTorch training | `.venv/Scripts/python.exe scripts/train_torch_policy.py` | 24 epochs on the cached split → `pytorch_policy.pt` + `pytorch_metrics.json` + `TORCH_POLICY.md` + DB rows (requires the `.npz` from baseline training) |
| Level benchmark | `.venv/Scripts/python.exe scripts/benchmark_levels.py --games 2 --max-plies 80 --time-limit 0.35` | Headless adjacent matches → `experiments/level_benchmark.json/.md` (supports `--pairs 3,4` for selective re-runs) |

Server: `.venv/Scripts/uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000` →
<http://127.0.0.1:8000>. Migrations: `alembic upgrade head` (SQLite or PostgreSQL).

---

## 19. Testing

- **Backend pytest (28 tests)** — `backend/tests/`: API flows (register/guest/auth guard, seeded
  levels, locked-level creation rejection, illegal-move rejection without mutation, legal move +
  AI reply, undo/redo full-turn semantics, cross-user ownership isolation, AI move legality at
  every level, mate-position analysis, lesson validity + server-checked attempts, analytics derivedness); engine units (evaluation
  symmetry, mate-in-1 search, search never returns illegal moves, WDL normalization, feature
  planes/move encoding, python-chess rule fixtures); progression rule (win unlocks, draw does not);
  black-side games (AI opens, then your turn) and resign (§16.3).
- **Browser smoke suite** — `tests/e2e/test_smoke.py` (Playwright + system Chrome): dashboard
  renders real API data for a fresh guest; a real `e2e4` move produces an AI reply (2 moves);
  the academy opens a lesson and reveals its solution. Any page error fails the suite.
- **Static checks** — `node --check` on every frontend module; `compileall` on backend/scripts/tests.
- **Migration check** — `alembic upgrade head` verified on a scratch database (14 tables incl.
  `alembic_version`, `games.source` present and indexed).

Run: `.venv/Scripts/python.exe -m pytest backend/tests -q` ·
`.venv/Scripts/python.exe tests/e2e/test_smoke.py` (server must be running).

---

## 20. Honest limitations

**Data/ML.** Models trained on 39,991 of 2,632,753 rows (full-file training not yet run); no
side-to-move/castling/en-passant/history features exist in the source; promotions excluded from
targets; exact-position grouping only (near-duplicates can cross splits); gradient boosting capped
at 50 classes and excluded from Level 4's live config after measured harm; no value/outcome model
is possible from this dataset; WDL is a heuristic, explicitly labelled as such.

**Strength calibration.** The adjacent-level benchmark is 2 deterministic games per pair from the
standard start — it measures one opening line per pair, is not an Elo, and leaves the L3/L4
ordering unverified. Varied starting positions and larger samples are required for credible ratings.

**Product/ops.** Player model is statistical (v1), not neural, and does not learn online (see §10.1);
you may play as White or Black (§16.3); no WebSocket/live sync (REST round-trips only); no PGN
variation browsing (mainline only; variations are stripped on import); internal search has no
transposition table/opening book; PostgreSQL is configured and migrated but not CI-verified;
no production deployment hardening (secrets, rate limits, TLS).

None of these are hidden: each is flagged in the relevant report, the UI copy, or
[`docs/ROADMAP.md`](docs/ROADMAP.md).

---

## 21. Roadmap and extension points

From [`docs/ROADMAP.md`](docs/ROADMAP.md) — Phases 1–8 complete, Phase 9 (finalization) in progress:

1. **Strength calibration** — varied-start, larger-sample matches with confidence intervals; tune
   until monotonic; resolve L3 vs L4.
2. **Stronger ML** — train on the full 2.63M rows; richer features if a contextual dataset is
   obtained; outcome-labelled data for a calibrated WDL / value net; self-play fine-tuning.
3. **Real-time & scale** — WebSocket streaming, structured logging/request IDs, rate limiting,
   analysis cancellation, PostgreSQL integration tests.
4. **Learning science** — larger academy, spaced repetition, multi-move exercises, lesson-to-game
   correlation experiments, accessibility review.

Natural extension seams already in the code: swap `ProfileService`'s estimator behind its interface,
add a `LevelConfig` entry + `LEVEL_MODELS` mapping for a new artifact, implement `MoveStrategy`
subclasses for new opponent types, or point `DATABASE_URL` at PostgreSQL — none require touching
the API layer.

---

## 22. Quick start, sign-in database, and reference lists

This section merges the former short README into this document, so nothing is lost. Read it first
if you only need to run the app.

### 22.1 Quick start — how to run the project

The backend and the frontend run together in one command. FastAPI also serves the HTML, CSS, and
JavaScript from `frontend/`, so there is no second server and no frontend build step.

**Prerequisites:** Python **3.12** (tested), a modern browser, and optionally Stockfish 17.1
(Windows AVX2 binary) for full Level 10 strength (see §22.1 step 6).

**Step 1 — One-time setup (only the first time).** Windows (Git Bash, PowerShell, or cmd):

```bash
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install --upgrade pip
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m backend.seed
```

On macOS or Linux, use `python3.12 -m venv .venv`, `source .venv/bin/activate`, and
`pip install -r requirements.txt` instead. In Git Bash you can also `source .venv/Scripts/activate`;
in cmd/PowerShell use `.venv\Scripts\activate`.

**Step 2 — Configure.**

```bash
cp .env.example .env
```

Set a strong `SECRET_KEY` in `.env`. SQLite is the default (`DATABASE_URL=sqlite:///./chess_intelligence.db`).
For PostgreSQL set, for example:

```bash
# .env
DATABASE_URL=postgresql+psycopg://chess:chess@localhost:5432/chess_intelligence
```

Then apply migrations: `alembic upgrade head`. Development can also auto-create tables at startup;
PostgreSQL is supported by the SQLAlchemy layer; the tests run on SQLite.

**Step 3 — Start the app (one line).** From the project folder:

```bash
.venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Add `--reload` to restart the server automatically after you save a Python file.

**Step 4 — Open in the browser.**

- http://127.0.0.1:8000 — splash page with Sign in, Create account, and Continue as guest, then the dashboard.
- http://127.0.0.1:8000/docs — interactive API docs (see §14).

The site opens on the splash page (`frontend/splash.html`). The guest button creates a throwaway
session; sign-in and sign-up keep progress across browsers. You can also open the account panel
from the sidebar later (§12.1, §15).

**Step 5 — Stop.** Press Ctrl+C in the terminal that runs the server.

The SQLite database file `chess_intelligence.db` is created in the project root on first start, and
levels and lessons are seeded if they are missing (`python -m backend.seed`, §11.1).

**Step 6 — Optional extras.**

```bash
pip install -r requirements-torch.txt   # Level 7–8 neural policy (PyTorch)
pip install -r requirements-dev.txt     # Playwright browser smoke tests
```

The app runs without PyTorch; Levels 7–8 fall back to search when the neural artifact cannot be loaded.

Stockfish (optional): the application looks for `stockfish/stockfish.exe`. Official binary:
<https://github.com/official-stockfish/Stockfish/releases/tag/sf_17.1>. Download
`stockfish-windows-x86-64-avx2.zip`, extract the `.exe`, and place/rename it at that path. The
engine is invoked only through its UCI interface. Without it, Level 10 falls back to deep
alpha-beta and the UI reports `Search fallback`.

**What works today (summary).** Chess gameplay with python-chess as the sole authority on legality
(castling, en passant, promotion, check/checkmate/stalemate, threefold/fivefold repetition,
fifty/seventy-five-move rules, insufficient material); you choose White or Black; persistent games,
PGN, undo/redo of complete turns, restart, resumption; click chessboard with legal-move dots,
captures, check highlighting, promotion picker, captured pieces, move list, evaluation bar; PGN
export. Ten AI levels (§7), move analysis (§9), personalized player model (§10, §10.1), Learning
Academy (six categories — attacking, defensive, tactics, openings, endgames, strategy — 12 seeded
lessons with FEN positions and legal SAN/UCI lines, validated at seed time; exercise board,
server-side checking, demo step-through, explanations, alternatives, attempt history, skill
tracking; recommendations from weakest measured skills; counts from database rows, never hard-coded),
analytics (§14, §15: dashboard, progress, profile, per-game analysis; empty states when there is
not enough evidence; no fabricated data), ML pipeline (§6), and software patterns (§13). Full detail
is in §§1–21; this summary does not replace them.

### 22.2 How to watch the database (see the stored data)

By default the app uses one SQLite file: `chess_intelligence.db` in the project root. It is created
on first start. If you set a different `DATABASE_URL` in `.env`, watch that database instead (see
PostgreSQL below). The table list is in §12 and the account columns are in §12.1.

**Option 1 — DB Browser for SQLite (easiest, you see tables and rows).**

1. Install **DB Browser for SQLite** from <https://sqlitebrowser.org> (free).
2. Open the program and click **Open Database**.
3. Select `chess_intelligence.db` in the project root.
4. Click the **Browse Data** tab.
5. Pick a table from the table list (for example `users`, `games`, or `moves`). You see one row per record.
6. To run your own query, open the **Execute SQL** tab, type the query, and click **Run**.

**Option 2 — Python command line (no installation).** You need one SQL statement per command.
Run these from the project folder:

```bash
# List all tables
.venv/Scripts/python.exe -m sqlite3 chess_intelligence.db "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"

# See accounts (never select hashed_password)
.venv/Scripts/python.exe -m sqlite3 chess_intelligence.db "SELECT id, username, email, is_guest FROM users LIMIT 5;"

# Count games
.venv/Scripts/python.exe -m sqlite3 chess_intelligence.db "SELECT count(*) FROM games;"
```

On macOS or Linux, use `python -m sqlite3` instead of `.venv/Scripts/python.exe -m sqlite3`.

**Option 3 — VS Code.** Install the **SQLite** extension (by Alexandr Evdokimov), open
`chess_intelligence.db` from the Explorer **SQLITE EXPLORER** view, then click a table or run a
query to see the rows in the editor.

**PostgreSQL (only if you set `DATABASE_URL` to PostgreSQL).** Use **pgAdmin**
(<https://www.pgadmin.org>) or **DBeaver**, connect to host `localhost`, port `5432`, database
`chess_intelligence` with the user and password from your `DATABASE_URL`, then open
**Schemas → public → Tables**. Or in a terminal run
`psql "postgresql://chess:chess@localhost:5432/chess_intelligence" -c "\dt"` to list tables.

**Safety rules:**

- For viewing only, copy the file first (`cp chess_intelligence.db backup.db`) and open the copy. This stops a lock or a bad edit from the viewer while the server runs.
- Do not edit, delete, or rename `chess_intelligence.db` while the server runs.
- Do not print or share `hashed_password`, `SECRET_KEY`, or a login token. They are secrets.
- To start again with empty data, stop the server, delete `chess_intelligence.db`, then run `python -m backend.seed`.

### 22.3 Security notes

- Secrets belong in `.env`, which is ignored. Never commit it.
- The development default `SECRET_KEY` must be replaced before any shared deployment.
- bcrypt hashes passwords; JWT tokens are time-limited (7 days by default).
- All game, lesson, and analytics queries are scoped to the authenticated user.
- Guest accounts are convenience sessions, not a production identity system.
- CORS is limited to the configured local origins.

See §17 for configuration and the known hardening gaps, stated plainly.

### 22.4 Third-party components

- [python-chess](https://python-chess.readthedocs.io/) — rules and UCI adapter.
- [Stockfish](https://stockfishchess.org/) — optional strong chess engine, GPLv3; binary is not committed.
- FastAPI, SQLAlchemy, scikit-learn, pandas, NumPy, Alembic, PyJWT, bcrypt.

### 22.5 Glossary (chess position text)

- **FEN** — one text line that stores a full position (pieces, turn, castling rights).
- **UCI** — a short move text, for example `e2e4` (from square, to square) and `e7e8q` for a promotion.
- **SAN** — the normal chess notation, for example `Nf3` or `Qxh5+`.
- **PGN** — the standard text record of a whole game (moves in SAN with headers).
- **CPL** — centipawn loss: how much score a move lost compared with the best move (100 cp = one pawn).
- **WDL** — White / Draw / Black win estimate shown in the UI. It is a heuristic estimate (§9), not a calibrated probability.

### 22.6 Documentation map

- [Architecture, UML, ER, sequence and data-flow diagrams](docs/ARCHITECTURE.md)
- [Development roadmap and phase checklist](docs/ROADMAP.md)
- [Dataset audit](dataset/reports/DATASET_AUDIT.md)
- [Experiment A: model comparison](experiments/MODEL_COMPARISON.md)
- [Experiment B: PyTorch policy](experiments/TORCH_POLICY.md)
- [Level match benchmark](experiments/LEVEL_BENCHMARK.md)

---

*Last verified against the codebase: server health OK with Stockfish detected when present; 28 backend
tests collected; database commands in §22.2 checked against the live `chess_intelligence.db`.
This file (`PROJECT_README.md`) is the only README in the repository.*
