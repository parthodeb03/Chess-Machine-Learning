import { apiFetch, escapeHtml, formatDate, qualityClass, toast } from './api.js';
import { initLayout } from './layout.js';
import { ChessBoard, parseFen } from './chessboard.js';

const user = await initLayout({
  active: 'play',
  title: 'Play Chess',
  subtitle: 'Human vs adaptive intelligence',
});

const params = new URLSearchParams(location.search);
const boardContainer = document.getElementById('game-board');
let game = null;
let levelsData = null;
let board = null;
let busy = false;
let analysisSeq = 0;
let gameOverShownFor = null;
let latestAnalysis = null;
let latestEvalCp = null;
let orientation = 'white';

const STARTING_COUNTS = { P: 8, N: 2, B: 2, R: 2, Q: 1 };
const CAPTURE_ORDER = ['Q', 'R', 'B', 'N', 'P'];
const GLYPHS = { P: '♟', N: '♞', B: '♝', R: '♜', Q: '♛', K: '♚' };

board = new ChessBoard(boardContainer, {
  fen: 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
  onMove: submitMove,
});

async function resolveGame() {
  document.getElementById('game-subheading').textContent = 'Preparing your match…';
  try {
    levelsData = await apiFetch('/api/levels');
    const requestedId = params.get('id');
    if (requestedId) {
      game = await apiFetch(`/api/games/${requestedId}`);
    } else {
      const requestedLevel = Number(params.get('level') || 0);
      if (requestedLevel >= 1 && requestedLevel <= 10) {
        game = await apiFetch('/api/games', {
          method: 'POST',
          body: JSON.stringify({ level: requestedLevel, player_color: 'white' }),
        });
      } else {
        const existing = await apiFetch('/api/games?limit=20');
        const active = existing.games.find((item) => item.status === 'in_progress');
        game = active
          ? await apiFetch(`/api/games/${active.id}`)
          : await apiFetch('/api/games', {
              method: 'POST',
              body: JSON.stringify({ level: levelsData.current_level || 1, player_color: 'white' }),
            });
      }
      history.replaceState({}, '', `game.html?id=${game.id}`);
    }
    renderGame();
    if (!game.is_game_over) refreshAnalysis();
    else handleGameOver();
  } catch (error) {
    toast(error.message, 'error');
    document.getElementById('game-subheading').textContent = error.message;
    if (error.status === 403 || error.status === 404) {
      setTimeout(() => { location.href = 'levels.html'; }, 1500);
    }
  }
}

function levelInfo() {
  return levelsData?.levels.find((level) => level.id === game.level);
}

function playerTurn() {
  return game && game.status === 'in_progress' && game.turn === 'white' && !busy;
}

function renderGame() {
  if (!game) return;
  const info = levelInfo();
  const lastMoveRecord = game.moves.at(-1);
  const from = lastMoveRecord?.uci?.slice(0, 2);
  const to = lastMoveRecord?.uci?.slice(2, 4);
  board.setPosition({
    fen: game.fen,
    legalMoves: playerTurn() ? game.legal_moves : [],
    lastMove: from ? { from, to } : null,
    inCheck: game.in_check,
    turn: game.turn,
    disabled: !playerTurn(),
  });

  document.getElementById('game-heading').textContent = `Level ${game.level} · ${info?.title || 'Adaptive match'}`;
  document.getElementById('game-subheading').textContent = info
    ? `${info.algorithm} · ${info.description}`
    : 'Legal moves validated by python-chess.';
  document.getElementById('level-pill').textContent = `Level ${game.level}`;
  const turnPill = document.getElementById('turn-pill');
  turnPill.innerHTML = game.is_game_over
    ? `<i class="status-dot offline"></i> ${resultText()}`
    : `<i class="status-dot"></i> ${game.turn === 'white' ? 'Your move' : 'AI to move'}`;
  document.getElementById('ai-algorithm').textContent = info?.algorithm || 'Adaptive policy';
  document.getElementById('level-number').textContent = game.level;
  document.getElementById('level-title').textContent = info?.title || `Level ${game.level}`;
  document.getElementById('level-description').textContent = info?.description || '';
  document.getElementById('level-depth').textContent = info?.search_depth ? `${info.search_depth} ply` : 'policy';
  document.getElementById('level-adaptive').textContent = info?.adaptive ? 'Enabled' : 'Off';
  document.getElementById('level-engine').textContent = info?.uses_stockfish
    ? (game.stockfish_available ? 'Stockfish' : 'Fallback')
    : (info?.uses_policy ? 'ML + search' : 'Search');

  document.getElementById('human-name').textContent = user.username;
  document.getElementById('human-avatar').textContent = user.username.slice(0, 1).toUpperCase();
  document.getElementById('undo-btn').disabled = !game.can_undo || busy;
  document.getElementById('redo-btn').disabled = !game.can_redo || busy;
  document.getElementById('move-count').textContent = `${game.moves.length} ${game.moves.length === 1 ? 'move' : 'moves'}`;
  document.getElementById('thinking-pill').hidden = !busy;

  renderCaptured();
  renderMoveList();
  renderEval();
  renderLastMove();
  renderControls();
}

function renderCaptured() {
  const pieces = parseFen(game.fen);
  const remaining = { w: {}, b: {} };
  for (const piece of Object.values(pieces)) {
    remaining[piece.color][piece.type] = (remaining[piece.color][piece.type] || 0) + 1;
  }
  const capturedByWhite = [];
  const capturedByBlack = [];
  for (const type of CAPTURE_ORDER) {
    for (let i = 0; i < (STARTING_COUNTS[type] || 0) - (remaining.b[type] || 0); i += 1) capturedByWhite.push(type);
    for (let i = 0; i < (STARTING_COUNTS[type] || 0) - (remaining.w[type] || 0); i += 1) capturedByBlack.push(type);
  }
  document.getElementById('player-captured').innerHTML = capturedByWhite
    .map((type) => `<span class="cap-piece black" title="Captured ${type}">${GLYPHS[type]}</span>`).join('')
    || '<span class="capture-empty">No captures</span>';
  document.getElementById('ai-captured').innerHTML = capturedByBlack
    .map((type) => `<span class="cap-piece white" title="Captured ${type}">${GLYPHS[type]}</span>`).join('')
    || '<span class="capture-empty">No captures</span>';
}

function renderMoveList() {
  const list = document.getElementById('move-list');
  if (!game.moves.length) {
    list.innerHTML = '<div class="empty-state compact"><span class="empty-icon">♟</span><p>The game begins here.</p></div>';
    return;
  }
  const rows = [];
  for (let i = 0; i < game.moves.length; i += 2) {
    rows.push({
      number: game.moves[i].move_number,
      white: game.moves[i],
      black: game.moves[i + 1],
    });
  }
  list.innerHTML = rows.map((row) => `
    <div class="move-row">
      <span class="move-num">${row.number}.</span>
      <span class="move-cell">${moveCell(row.white)}</span>
      <span class="move-cell">${moveCell(row.black)}</span>
      <span class="move-eval">${formatEval(row.black?.eval_cp ?? row.white?.eval_cp)}</span>
    </div>
  `).join('');
  list.scrollTop = list.scrollHeight;
}

function moveCell(move) {
  if (!move) return '<span class="move-blank">—</span>';
  return `<span class="move-san">${escapeHtml(move.san)}</span><span class="move-quality ${qualityClass(move.quality)}" title="${escapeHtml(move.quality || 'Unclassified')}"></span>`;
}

function renderEval() {
  const last = game.moves.at(-1);
  if (last?.analysis?.wdl && Object.keys(last.analysis.wdl).length) latestAnalysis = last.analysis.wdl;
  const wdl = latestAnalysis || { white: 0.33, draw: 0.34, black: 0.33 };
  const white = Math.round(wdl.white * 100);
  const draw = Math.round(wdl.draw * 100);
  const black = Math.max(0, 100 - white - draw);
  document.getElementById('white-prob').textContent = `${white}%`;
  document.getElementById('draw-prob').textContent = `${draw}%`;
  document.getElementById('black-prob').textContent = `${black}%`;
  document.querySelector('.wdl-white').style.width = `${white}%`;
  document.querySelector('.wdl-draw').style.width = `${draw}%`;
  document.querySelector('.wdl-black').style.width = `${black}%`;
  document.getElementById('player-prob-text').textContent = `You (White): ${white}% win · ${draw}% draw`;
  const cp = last?.eval_cp ?? latestEvalCp ?? 0;
  document.getElementById('eval-number').textContent = formatEval(cp);
  const barPct = Math.max(4, Math.min(96, wdl.white * 100 + wdl.draw * 50));
  document.getElementById('eval-fill').style.height = `${barPct}%`;
  document.getElementById('eval-label').textContent = formatEval(cp);
  document.getElementById('eval-label').className = `eval-label ${cp < 0 ? 'black-advantage' : ''}`;
  renderEvalChart();
}

function renderEvalChart() {
  const svg = document.querySelector('#eval-chart svg');
  const history = game.eval_history.filter((item) => item.eval_cp !== null);
  if (history.length < 2) {
    svg.innerHTML = '<line x1="0" y1="27" x2="300" y2="27" stroke="#2b3442" stroke-width="1" stroke-dasharray="3 4"/><text x="150" y="22" text-anchor="middle" fill="#586273" font-size="8">Evaluation history builds as you play</text>';
    return;
  }
  const points = history.map((item, index) => {
    const x = (index / Math.max(1, history.length - 1)) * 300;
    const clamped = Math.max(-800, Math.min(800, item.eval_cp || 0));
    const y = 27 - (clamped / 800) * 22;
    return [x, y];
  });
  const polyline = points.map(([x, y]) => `${x},${y}`).join(' ');
  const area = `M0,27 L${polyline.replaceAll(' ', ' L')} L300,27 Z`;
  svg.innerHTML = `
    <defs><linearGradient id="evalGradient" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d9b86c" stop-opacity=".18"/><stop offset="1" stop-color="#d9b86c" stop-opacity="0"/></linearGradient></defs>
    <line x1="0" y1="27" x2="300" y2="27" stroke="#2b3442" stroke-width="1" stroke-dasharray="3 4"/>
    <path d="${area}" fill="url(#evalGradient)"/>
    <polyline points="${polyline}" fill="none" stroke="#d9b86c" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>
  `;
}

function renderLastMove() {
  const last = game.moves.at(-1);
  const qualityEl = document.getElementById('last-quality');
  if (!last) {
    qualityEl.textContent = 'Awaiting';
    qualityEl.className = 'quality-badge q-unclassified';
    document.getElementById('move-explanation').textContent = 'Make a move to receive engine-graded feedback and the stronger continuation.';
    return;
  }
  qualityEl.textContent = last.quality || 'Unclassified';
  qualityEl.className = `quality-badge ${qualityClass(last.quality)}`;
  const loss = last.analysis?.centipawn_loss;
  document.getElementById('move-explanation').textContent = last.analysis?.explanation
    || `${last.san} played${loss !== undefined ? ` · ${loss} cp loss` : ''}.`;
}

function renderControls() {
  const thinking = document.getElementById('thinking-line');
  thinking.hidden = !busy;
}

async function refreshAnalysis() {
  if (!game || game.is_game_over) return;
  const seq = ++analysisSeq;
  const gameId = game.id;
  try {
    const analysis = await apiFetch('/api/ai/analyze', {
      method: 'POST',
      body: JSON.stringify({ fen: game.fen, level: game.level }),
    });
    if (seq !== analysisSeq || gameId !== game.id || !game) return;
    if (analysis.wdl) {
      latestAnalysis = analysis.wdl;
      latestEvalCp = analysis.eval_cp;
      renderEval();
    }
    renderCandidates(analysis);
  } catch {
    const list = document.getElementById('candidate-list');
    if (list) list.innerHTML = '<span class="hint">Candidate analysis unavailable.</span>';
  }
}

function renderCandidates(analysis) {
  const list = document.getElementById('candidate-list');
  const source = document.getElementById('candidate-source');
  if (game.is_game_over) {
    list.innerHTML = '<span class="hint">Game complete.</span>';
    source.textContent = '—';
    return;
  }
  const policy = analysis.policy_candidates || [];
  if (analysis.best_san) {
    const items = [];
    items.push(`<span class="candidate-chip best"><small>best</small>${escapeHtml(analysis.best_san)}</span>`);
    for (const candidate of policy) {
      if (candidate.san && candidate.san !== analysis.best_san) {
        items.push(`<span class="candidate-chip">${escapeHtml(candidate.san)}</span>`);
      }
      if (items.length >= 5) break;
    }
    list.innerHTML = items.join('');
    source.textContent = policy.length ? 'model prior + search' : 'alpha-beta search';
  } else {
    list.innerHTML = '<span class="hint">No legal continuations.</span>';
  }
}

async function submitMove(from, to, promotion) {
  if (!playerTurn()) return;
  busy = true;
  renderGame();
  const started = performance.now();
  try {
    const payload = { uci: `${from}${to}` };
    if (promotion) payload.promotion = promotion;
    game = await apiFetch(`/api/games/${game.id}/move`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    latestAnalysis = null;
    latestEvalCp = null;
    busy = false;
    renderGame();
    if (game.is_game_over) {
      await handleGameOver();
    } else {
      refreshAnalysis();
      const elapsed = Math.round(performance.now() - started);
      if (elapsed > 1200) toast('AI replied with engine analysis complete.', 'info', 2200);
    }
  } catch (error) {
    busy = false;
    renderGame();
    toast(error.message, 'error');
    if (error.status === 409) {
      game = await apiFetch(`/api/games/${game.id}`).catch(() => game);
      renderGame();
    }
  }
}

async function undo() {
  if (!game.can_undo || busy) return;
  busy = true;
  renderGame();
  try {
    game = await apiFetch(`/api/games/${game.id}/undo`, { method: 'POST' });
    latestAnalysis = null;
    latestEvalCp = null;
    busy = false;
    renderGame();
    refreshAnalysis();
  } catch (error) {
    busy = false;
    renderGame();
    toast(error.message, 'error');
  }
}

async function redo() {
  if (!game.can_redo || busy) return;
  busy = true;
  renderGame();
  try {
    game = await apiFetch(`/api/games/${game.id}/redo`, { method: 'POST' });
    latestAnalysis = null;
    latestEvalCp = null;
    busy = false;
    renderGame();
    if (game.is_game_over) await handleGameOver();
    else refreshAnalysis();
  } catch (error) {
    busy = false;
    renderGame();
    toast(error.message, 'error');
  }
}

async function restart() {
  if (busy) return;
  busy = true;
  renderGame();
  try {
    game = await apiFetch(`/api/games/${game.id}/restart`, { method: 'POST' });
    history.replaceState({}, '', `game.html?id=${game.id}`);
    latestAnalysis = null;
    latestEvalCp = null;
    gameOverShownFor = null;
    document.getElementById('game-over-modal').hidden = true;
    document.body.classList.remove('modal-open');
    busy = false;
    renderGame();
    refreshAnalysis();
    toast('Fresh game started', 'success');
  } catch (error) {
    busy = false;
    renderGame();
    toast(error.message, 'error');
  }
}

function resultText() {
  if (game.status === 'white_win') return 'Victory';
  if (game.status === 'black_win') return 'Defeat';
  if (game.status === 'draw') return 'Draw';
  if (game.status === 'abandoned') return 'Abandoned';
  return game.turn === 'white' ? 'Your move' : 'AI to move';
}

async function handleGameOver() {
  if (gameOverShownFor === game.id) return;
  gameOverShownFor = game.id;
  board.setPosition({ fen: game.fen, legalMoves: [], disabled: true, inCheck: game.in_check, turn: game.turn });
  const win = game.status === 'white_win';
  const draw = game.status === 'draw';
  const title = win ? 'Victory' : draw ? 'Draw' : 'Defeat';
  document.getElementById('result-title').textContent = title;
  document.getElementById('result-glyph').textContent = win ? '♔' : draw ? '½' : '♚';
  document.getElementById('result-glyph').className = `result-glyph ${win ? 'win' : draw ? 'draw' : 'loss'}`;
  document.getElementById('result-eyebrow').textContent = win ? 'Level cleared' : draw ? 'Honourable result' : 'Game complete';
  const termination = game.termination ? game.termination.replaceAll('_', ' ') : 'game over';
  document.getElementById('result-subtitle').textContent = `${termination[0].toUpperCase()}${termination.slice(1)} at move ${Math.ceil(game.moves.length / 2)}. ${win ? 'The next intelligence level is now available.' : draw ? 'Win the level to unlock the next AI.' : 'Win this level to unlock the next AI.'}`;
  const playerMoves = game.moves.filter((move) => move.is_player_move);
  const avg = playerMoves.length
    ? Math.round(playerMoves.reduce((sum, move) => sum + (move.cp_loss || 0), 0) / playerMoves.length)
    : 0;
  document.getElementById('result-moves').textContent = game.moves.length;
  document.getElementById('result-cpl').textContent = avg;
  document.getElementById('result-accuracy').textContent = playerMoves.length ? `${Math.max(0, Math.min(100, Math.round(100 - avg / 10)))}%` : '—';
  document.getElementById('result-analysis').href = `analysis.html?game=${game.id}`;
  document.getElementById('result-next').href = win && game.level < 10 ? `game.html?level=${game.level + 1}` : 'levels.html';
  document.getElementById('result-next').textContent = win && game.level < 10 ? `Play level ${game.level + 1}` : 'Levels';

  const unlockNote = document.getElementById('unlock-note');
  unlockNote.hidden = true;
  try {
    levelsData = await apiFetch('/api/levels');
    const current = levelsData.levels.find((level) => level.id === game.level);
    const next = levelsData.levels.find((level) => level.id === game.level + 1);
    if (win && next?.status !== 'locked') {
      unlockNote.hidden = false;
      unlockNote.textContent = game.level === 10
        ? 'All ten levels cleared. The Grandmaster has been defeated.'
        : `Level ${game.level + 1} · ${next.title} unlocked.`;
    } else if (!win && current && current.status !== 'completed') {
      unlockNote.hidden = false;
      unlockNote.textContent = 'Level remains unlocked for another attempt.';
    }
    const profile = await apiFetch('/api/auth/profile');
    localStorage.setItem('aci_user', JSON.stringify(profile));
  } catch {
    // Result modal remains useful even if progression refresh fails.
  }
  document.getElementById('game-over-modal').hidden = false;
  document.body.classList.add('modal-open');
}

document.getElementById('undo-btn').addEventListener('click', undo);
document.getElementById('redo-btn').addEventListener('click', redo);
document.getElementById('restart-btn').addEventListener('click', restart);
document.getElementById('result-rematch').addEventListener('click', restart);
document.getElementById('flip-board').addEventListener('click', () => {
  orientation = orientation === 'white' ? 'black' : 'white';
  board.setOrientation(orientation);
});
document.getElementById('pgn-btn').addEventListener('click', async () => {
  try {
    const pgn = await apiFetch(`/api/games/${game.id}/pgn`);
    const blob = new Blob([pgn], { type: 'application/x-chess-pgn' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `adaptive-chess-level-${game.level}-${game.id.slice(0, 8)}.pgn`;
    link.click();
    URL.revokeObjectURL(url);
    toast('PGN exported', 'success');
  } catch (error) {
    toast(error.message, 'error');
  }
});
document.getElementById('game-over-modal').addEventListener('click', (event) => {
  if (event.target.id === 'game-over-modal') {
    event.currentTarget.hidden = true;
    document.body.classList.remove('modal-open');
  }
});

function formatEval(cp) {
  if (cp === null || cp === undefined) return '0.00';
  return `${cp >= 0 ? '+' : ''}${(cp / 100).toFixed(2)}`;
}

await resolveGame();
