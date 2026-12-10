# Architecture

This document describes the implemented milestone-1 architecture and the boundaries
that later research work must preserve.

## System context

```mermaid
flowchart LR
    U[Human player] -->|HTTPS / JSON| B[Browser SPA<br/>HTML/CSS/ES modules]
    B -->|REST + bearer JWT| A[FastAPI application]
    A --> DB[(SQLAlchemy database<br/>SQLite dev / PostgreSQL target)]
    A --> PC[python-chess<br/>rules authority]
    A --> ML[scikit-learn policy models<br/>joblib]
    A --> PT[PyTorch policy<br/>.pt]
    A --> SF[Stockfish UCI<br/>optional]
    A --> FS[Static frontend files]
    A -.->|no training at startup| TRAIN[Offline training pipeline]
    TRAIN --> CSV[(CHESS_DATA.csv)]
    TRAIN --> ML
```

### Runtime boundaries

| Concern | Owner |
|---|---|
| Legal move generation, check, mate, draw | `python-chess` via `GameService` |
| Game persistence and ownership | SQLAlchemy repositories and FastAPI auth dependencies |
| AI move choice | `AIPlayer`, `SearchEngine`, policy service, Stockfish adapter |
| Move quality and WDL estimate | `backend/analytics/move_analysis.py` |
| Personalized behavior | `ProfileService` from persisted move data |
| Lesson validity | seed-time python-chess replay + attempt-time server validation |
| Statistics | queries over persisted games, moves, analyses, lesson attempts |
| Model training | offline CLI, never the FastAPI startup path |

The frontend renders the board from FEN, but it never decides whether a move is legal.
The backend legal-move list drives highlights and validates every submitted UCI string.

## Component architecture

```mermaid
flowchart TD
    subgraph Frontend
      L[layout.js / auth shell]
      G[game.js + chessboard.js]
      D[dashboard.js]
      LE[learning.js]
      AN[analysis.js]
      PR[progress.js / profile.js]
      API[api.js client]
    end

    subgraph API["FastAPI api/"]
      AUTH[auth.py]
      GAMES[games.py]
      AIAPI[ai.py]
      LEVELS[levels.py]
      LESSONS[learning.py]
      ANALYTICS[analytics.py]
    end

    subgraph Services
      GS[GameService]
      LS[LevelService]
      PS[ProfileService]
      LNS[LearningService]
    end

    subgraph Domain
      SEARCH[SearchEngine + evaluation]
      AIP[AIPlayer + LevelFactory]
      ANLY[Move analysis + tactics + WDL]
      POLICY[PolicyService]
    end

    subgraph Persistence
      REPOS[Repositories]
      MODELS[SQLAlchemy models]
      DB[(Database)]
    end

    G --> API
    D --> API
    LE --> API
    AN --> API
    PR --> API
    API --> AUTH
    API --> GAMES
    API --> AIAPI
    API --> LEVELS
    API --> LESSONS
    API --> ANALYTICS
    GAMES --> GS
    LEVELS --> LS
    ANALYTICS --> PS
    LESSONS --> LNS
    GS --> SEARCH
    GS --> AIP
    GS --> ANLY
    AIP --> POLICY
    AIP --> SEARCH
    GS --> REPOS
    LS --> REPOS
    LNS --> REPOS
    PS --> REPOS
    REPOS --> MODELS
    MODELS --> DB
```

## Class diagram

```mermaid
classDiagram
    class GameService {
      +create_game(user, level, color) Game
      +state(game) dict
      +play_player_move(user, game_id, uci, promotion) dict
      +undo(user, game_id) dict
      +redo(user, game_id) dict
      +restart(user, game_id) dict
      -_play_and_record(game, board, move, is_player)
      -_finish_if_over(game, board) bool
      -_board_from_moves(game) Board
      -_pgn(board) str
    }

    class SearchEngine {
      -time_limit float
      -node_limit int
      -quiescence_enabled bool
      +search(board, depth, policy, root_bias) SearchResult
      -_negamax(board, depth, alpha, beta, ply, policy) int
      -_quiescence(board, alpha, beta, ply, qdepth) int
      -_ordered(board, moves, policy) list
    }

    class AIPlayer {
      +choose_move(board, config, policy, profile) Move
      +choose(board, level, profile) AIResult
      -_policy_choice(board, policy, randomness) Move
      -_adaptive_bias(board, move, profile) int
    }

    class PolicyService {
      +available_models() dict
      +predict(board, level) dict
      +metadata() dict
    }

    class MoveCommand {
      +execute() Move
      +undo() void
    }

    class LevelFactory {
      +get(level) LevelConfig
      +all() list
    }

    class LearningService {
      +categories_for_user(user_id) list
      +lessons_for_user(user_id, category) list
      +lesson_detail(user_id, slug) dict
      +submit_attempt(user, slug, moves) dict
      +progress(user_id) dict
      +recommendations(user) list
    }

    class ProfileService {
      +update_after_game(db, game) void
      -_phase(board) str
      -_avg(values) float
    }

    class StockfishAdapter {
      +available bool
      +analyse(board, depth, time_limit) dict
      +choose_move(board, depth, time_limit) Move
      +close() void
    }

    GameService --> MoveCommand : executes
    GameService --> SearchEngine : analysis
    GameService --> AIPlayer : AI turn
    GameService --> ProfileService : completed game
    GameService --> LevelService : progression
    AIPlayer --> SearchEngine
    AIPlayer --> PolicyService
    AIPlayer --> StockfishAdapter
    LevelFactory --> AIPlayer : configures
    LearningService --> Lesson : validates
```

### Implemented design patterns

| Pattern | Real implementation |
|---|---|
| **Factory** | `LevelFactory` returns immutable `LevelConfig` objects for levels 1–10. |
| **Strategy** | `MoveStrategy` defines the AI context interface; `AIPlayer` executes policy-only, search, adaptive, or Stockfish strategy according to `LevelConfig`. |
| **Command** | `MoveCommand` encapsulates a validated board push and supports stack restoration. Used by `GameService`. |
| **State** | `GameState` enforces valid transitions (`in_progress` → win/draw/abandoned) so completed games cannot be reactivated. Used by `GameService`. |
| **Adapter** | `StockfishAdapter` hides UCI process details behind a small application interface and supports graceful absence/failure. |
| **Repository** | `UserRepository`, `GameRepository`, `LevelRepository`, `LearningRepository` abstract persistence. |
| **Service Layer** | `GameService`, `LevelService`, `ProfileService`, `LearningService` own business rules independent of routers. |
| **Observer** | The frontend preference publisher (`subscribePrefs`) notifies every live board/preview when display settings change. `EventBus` is a backend scaffold, not a completed real-time subsystem. |
| **MVC-style separation** | HTML/CSS/JS views, FastAPI controllers, SQLAlchemy models/services; no frontend framework. |

The `EventBus` backend class is a scaffold for future WebSocket broadcasting. It is
not claimed as a completed real-time subsystem.

## Database ER diagram

```mermaid
erDiagram
    users ||--|| player_profiles : has
    users ||--o{ games : owns
    users ||--o{ level_progress : progresses
    users ||--o{ lesson_attempts : attempts
    users ||--o{ player_skill_stats : has

    levels ||--o{ level_progress : tracks
    games ||--o{ moves : contains
    moves ||--|| move_analysis : graded_by

    lesson_categories ||--o{ lessons : contains
    lessons ||--o{ lesson_attempts : receives

    model_versions ||--o{ training_history : records

    users {
      int id PK
      string email UK
      string username UK
      string hashed_password
      bool is_guest
      datetime created_at
    }
    player_profiles {
      int id PK
      int user_id FK,UK
      string display_name
      int current_level
      int highest_unlocked
      int total_games
      int wins
      int losses
      int draws
      json behavior
    }
    levels {
      int id PK
      string slug UK
      string title
      string algorithm
      text description
      json config
    }
    level_progress {
      int id PK
      int user_id FK
      int level_id FK
      string status
      int attempts
      int wins
      int losses
      int draws
    }
    games {
      string id PK
      int user_id FK
      int level
      string source
      string status
      string result
      text pgn
      string fen
      json redo_stack
      datetime started_at
    }
    moves {
      int id PK
      string game_id FK
      int ply
      int move_number
      string uci
      string san
      bool is_player_move
      int cp_loss
      int eval_cp
    }
    move_analysis {
      int id PK
      int move_id FK,UK
      string best_uci
      int centipawn_loss
      string quality
      json tactical_tags
      json wdl
    }
    lesson_categories {
      int id PK
      string slug UK
      string title
    }
    lessons {
      int id PK
      string slug UK
      int category_id FK
      string fen
      json solution_moves
      string practice_fen
      json practice_solution
    }
    lesson_attempts {
      int id PK
      int user_id FK
      int lesson_id FK
      float score
      bool passed
      json answers
    }
    player_skill_stats {
      int id PK
      int user_id FK
      string category_slug
      float score
      int attempts
      int passed
    }
    model_versions {
      int id PK
      string name
      string algorithm
      string path
      json metrics
    }
    training_history {
      int id PK
      int model_version_id FK
      int dataset_rows
      json params
      json metrics
    }
```

### Data rules
- Model binaries are stored in `trained_models/`; SQL rows contain paths and metrics.
- Move analysis is one-to-one with a move and cascade-deletes with the move.
- Undo removes the AI reply + player move (a complete turn), restoring the stored FEN.
- User isolation is enforced in repository queries, not just router inputs.

## Sequence: human move → AI reply → persistence

```mermaid
sequenceDiagram
    participant Browser
    participant API as games.py
    participant Service as GameService
    participant PC as python-chess
    participant An as MoveAnalysis
    participant AI as AIPlayer
    participant DB

    Browser->>API: POST /api/games/{id}/move {uci}
    API->>Service: play_player_move(user, id, uci)
    Service->>DB: load game + moves (user-scoped)
    Service->>PC: rebuild board by replaying stored UCI
    PC-->>Service: legal move set
    Service->>PC: validate submitted move
    Service->>An: analyze before/after (search)
    An-->>Service: quality, CPL, tags, WDL
    Service->>PC: MoveCommand.execute()
    Service->>DB: persist move + analysis
    alt game continues
      Service->>AI: choose(board, level, profile)
      AI->>PC: legal candidates only
      AI-->>Service: legal AI move + source
      Service->>An: grade AI move
      Service->>PC: apply AI move
      Service->>DB: persist AI move + analysis
    else game over
      Service->>DB: update result/status/PGN/completion
    end
    Service-->>API: serialized authoritative state
    API-->>Browser: FEN, legal moves, history, WDL, quality
```

## Sequence: completed game → personalization

```mermaid
sequenceDiagram
    participant Service as GameService
    participant Level as LevelService
    participant Profile as ProfileService
    participant DB

    Service->>DB: mark game terminal, save PGN
    Service->>Level: record_game_result(game, player_result)
    Level->>DB: increment attempts/wins/losses/draws
    alt player won
      Level->>DB: complete level and unlock next
    end
    Level->>DB: update profile totals/current level
    Service->>Profile: update_after_game(game)
    Profile->>DB: load stored moves and analyses
    Profile->>Profile: replay positions, compute phase CPL, tags, skills
    Profile->>DB: save behavior JSON and updated_at
    Service-->>API: final state
```

## Data flow: ML training and inference

```mermaid
flowchart LR
    CSV[CHESS_DATA.csv] --> SAMPLE[Deterministic chunk sampling]
    SAMPLE --> VALID[Validate origin/destination<br/>exclude promotions]
    VALID --> FEAT[12 × 64 binary planes]
    VALID --> LABEL[from×64+to class]
    FEAT --> SPLIT[Exact-position hash split 80/10/10]
    LABEL --> SPLIT
    SPLIT --> TRAIN[Decision Tree / Logistic / RF / HGB / MLP]
    TRAIN --> GB[GB limited to top-50 move classes\nfor deployable latency]
    GB --> METRICS[Top-1/3/5, macro F1, latency, size]
    TRAIN --> METRICS
    SPLIT --> PT[PyTorch 768-512-512-4096 MLP]
    PT --> METRICS
    TRAIN --> JOBLIB[trained_models/*.joblib]
    PT --> TORCHART[trained_models/pytorch_policy.pt]
    TRAIN --> META[metadata + SQL model registry]
    JOBLIB --> CACHE[Lazy in-memory PolicyService cache]
    TORCHART --> CACHE
    CACHE --> PRIOR[Legal-move policy prior]
    PRIOR --> ORDER[Search move ordering / level policy]
    ORDER --> LEGAL[Blocked by python-chess legality]
```

**Leakage control:** no side-to-move feature exists in the CSV. The moved piece's
colour can only be obtained from the target label, so it is not used as input.
Promotions are excluded from the target because from/to cannot encode the choice.
Exact positions are grouped, though near-duplicates cannot be fully grouped without
game IDs. Gradient boosting is constrained to the 50 most frequent move classes:
HistGradientBoosting fits one tree per class per iteration, and fitting all observed
labels made both training and inference impractical for a playable level. Its
metrics still count misses on the full test label set.

## Sequence: PGN import

```mermaid
sequenceDiagram
    participant Browser
    participant API as games.py
    participant Service as GameService
    participant PGN as python-chess PGN
    participant An as MoveAnalysis
    participant DB

    Browser->>API: POST /api/games/import-pgn {pgn, player_color}
    API->>Service: import_pgn(user, pgn, color)
    Service->>PGN: parse headers + mainline
    Service->>Service: strict SAN token validation
    alt invalid token, illegal move, custom FEN, or >160 plies
      Service-->>API: GameError
      API-->>Browser: 400 with reason
    else valid
      loop every mainline move
        Service->>An: shallow grade (depth 1)
        Service->>DB: Move + MoveAnalysis
      end
      Service->>DB: Game(source=pgn, result from header)
      Service-->>API: review-only state
      API-->>Browser: 201
    end
```

Imported games never call level progression or `ProfileService.update_after_game`.
`source` distinguishes them from played games, and the UI labels them review-only.

## Lesson validation flow

```mermaid
flowchart TD
    SEED[Seed data] --> FEN[Parse FEN with python-chess]
    FEN --> LEGAL[Replay every SAN demo move]
    FEN --> UCI[Replay every UCI practice move]
    LEGAL --> OK{All legal?}
    UCI --> OK
    OK -- no --> FAIL[Startup fails loudly]
    OK -- yes --> PUBLISH[Persist lesson]
    USER[User submits move] --> SERVER[FastAPI validates legality]
    SERVER --> COMPARE[Compare against server-held solution]
    COMPARE --> ATTEMPT[Persist attempt + update skill]
```

No lesson configuration is accepted merely because it looks plausible.

## Risk register

| Risk | Mitigation |
|---|---|
| Dataset leakage / near-duplicate positions | Exact-position group split; documented residual risk; no target-derived side-to-move feature. |
| ML predicts an illegal move | Policy output is intersected with python-chess legal moves; AI never bypasses rules. |
| Weak policy accuracy | Labeled as prior, not chess strength; search/Stockfish carry tactical strength; metrics reported honestly. |
| Stockfish missing or crashes | Adapter marks unavailable and falls back to bounded alpha-beta. |
| Imported PGN contains invalid/truncated notation | Strict SAN token validation rejects rather than importing a partial game. |
| PyTorch artifact absent or incompatible | Policy load fails gracefully; Levels 7–8 continue with search. |
| Analysis latency blocks gameplay | Search has time/node limits; analysis depth is bounded; separate background jobs are future work. |
| Python recursion/search cost | Node/time limits and quiescence depth cap. |
| SQLite vs PostgreSQL divergence | SQLAlchemy types and Alembic migration; PostgreSQL CI is still roadmap. |
| Guest data loss | Clear guest labeling; account creation supported. |
| Completed game reactivation | `GameState` transition guard. |
| Invalid lessons | Startup validation prevents publish. |
| Model binary bloat in DB | Binaries on disk, metadata only in SQL. |
| Fabricated analytics | Empty states and measured fields only; WDL labeled estimate. |
| UI/backend state drift | Every mutation returns authoritative state; client does not locally adjudicate legality. |

## Future extension points

- `MoveStrategy` concrete classes if level behavior grows beyond config branching.
- `EventBus` → WebSocket fan-out once real-time sessions are added.
- PyTorch value model and broader policy input context.
- Outcome-labelled dataset for calibrated WDL.
- Background task queue for long training/analysis jobs.
