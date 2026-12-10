import { apiFetch, escapeHtml, formatDate, qualityClass, resultLabel, toast } from './api.js';
import { initLayout, renderError } from './layout.js';

await initLayout({
  active: 'analysis',
  title: 'Game Analysis',
  subtitle: 'Engine-graded review and move quality',
});

const listEl = document.getElementById('analysis-game-list');
const detailEl = document.getElementById('analysis-detail');
let games = [];
let currentGame = null;
let currentAnalysis = null;

const QUALITY_COLORS = {
  Brilliant: '#67d4c2', Great: '#7fa8e8', Best: '#84c59c', Excellent: '#a8c57f',
  Good: '#c7c58c', Inaccuracy: '#e0bc6f', Mistake: '#dc9864', Blunder: '#dd7b7b',
  'Missed Win': '#c68bdd', 'Blind Spot': '#c98282', Unclassified: '#586273',
};

async function loadGames() {
  try {
    const data = await apiFetch('/api/games?limit=50');
    games = data.games.filter((game) => game.move_count > 0 || game.status !== 'in_progress');
    renderGameList();
    if (!games.length) {
      listEl.innerHTML = '<div class="empty-state compact"><span class="empty-icon">♟</span><p>No analyzed games yet.</p></div>';
      detailEl.innerHTML = `<div class="panel no-analysis"><span class="empty-icon" style="margin:0 auto 12px">♜</span><h2>Your analysis library is empty</h2><p>Play a game and every move will be graded and stored here.</p><a class="btn btn-gold" href="game.html">Play a game</a></div>`;
      return;
    }
    const queryId = new URLSearchParams(location.search).get('game');
    const selected = games.find((game) => game.id === queryId) || games[0];
    await selectGame(selected.id, false);
  } catch (error) {
    renderError(listEl, error, loadGames);
  }
}

function renderGameList() {
  listEl.innerHTML = games.map((game) => {
    const imported = game.source === 'pgn';
    const outcome = game.status === 'white_win' ? 'win' : game.status === 'black_win' ? 'loss' : game.status === 'draw' ? 'draw' : '';
    return `
      <button class="analysis-game-item ${game.id === currentGame?.id ? 'active' : ''}" data-game="${game.id}" type="button">
        <span class="mini-level">${imported ? 'PGN' : `L${game.level}`}</span>
        <div><strong>${imported ? 'Imported PGN' : `Level ${game.level}`} · ${resultLabel(game.status)}</strong><small>${formatDate(game.started_at)} · ${game.move_count} moves</small></div>
        <span class="result-dot ${outcome}"></span>
      </button>
    `;
  }).join('');
  listEl.querySelectorAll('[data-game]').forEach((button) => {
    button.addEventListener('click', () => selectGame(button.dataset.game, true));
  });
}

async function selectGame(id, updateUrl = true) {
  if (updateUrl) history.replaceState({}, '', `analysis.html?game=${id}`);
  detailEl.innerHTML = '<div class="panel analysis-main-panel"><div class="skeleton skeleton-card" style="height:320px"></div></div>';
  try {
    const [analysis, game] = await Promise.all([
      apiFetch(`/api/games/${id}/analysis`),
      apiFetch(`/api/games/${id}`),
    ]);
    currentAnalysis = analysis;
    currentGame = game;
    renderGameList();
    renderAnalysis();
  } catch (error) {
    renderError(detailEl, error, () => selectGame(id, false));
  }
}

function renderAnalysis() {
  const analysis = currentAnalysis;
  const game = currentGame;
  const playerMoves = game.moves.filter((move) => move.is_player_move);
  const avgCpl = analysis.average_centipawn_loss || 0;
  const blunders = (analysis.quality_counts.Blunder || 0) + (analysis.quality_counts['Blind Spot'] || 0);
  const tacticalTags = new Set();
  playerMoves.forEach((move) => (move.analysis?.tactical_tags || []).forEach((tag) => tacticalTags.add(tag)));
  const completed = game.status !== 'in_progress';
  const imported = game.source === 'pgn';
  const lastWdl = [...game.moves].reverse().find((move) => move.analysis?.wdl)?.analysis?.wdl;
  const result = game.status === 'white_win' ? 'Victory' : game.status === 'black_win' ? 'Defeat' : game.status === 'draw' ? 'Draw' : resultLabel(game.status);

  detailEl.innerHTML = `
    <div class="panel analysis-main-panel">
      <div class="analysis-topline">
        <div>
          <span class="eyebrow">${imported ? 'PGN review' : `Level ${game.level} review`}</span>
          <h2>${escapeHtml(result)} · ${imported ? 'imported game' : `vs ${escapeHtml(game.termination || 'adaptive AI')}`}</h2>
          <p>${formatDate(game.started_at, true)} · ${game.moves.length} plies · ${escapeHtml(game.player_color)}${imported ? ' · review only' : ''}</p>
        </div>
        <div class="analysis-top-actions">
          <span class="pill ${game.status === 'white_win' ? 'pill-green' : game.status === 'black_win' ? 'pill-red' : 'pill-gold'}">${escapeHtml(resultLabel(game.status))}</span>
          ${!completed ? `<a class="btn btn-gold btn-sm" href="game.html?id=${game.id}">Resume</a>` : ''}
          <button class="btn btn-outline btn-sm" id="analysis-pgn" type="button">PGN</button>
        </div>
      </div>

      <div class="analysis-summary-grid">
        <div><span>Player moves</span><strong>${playerMoves.length}</strong></div>
        <div><span>Average CPL</span><strong>${Math.round(avgCpl)}</strong></div>
        <div><span>Blunders</span><strong>${blunders}</strong></div>
        <div><span>Est. accuracy</span><strong>${playerMoves.length ? Math.max(0, Math.min(100, Math.round(100 - avgCpl / 10))) : '—'}${playerMoves.length ? '%' : ''}</strong></div>
      </div>

      <div class="analysis-chart-panel">
        <div class="chart-title"><strong>Evaluation history</strong><span>White perspective · centipawns</span></div>
        ${renderEvalGraph(analysis.eval_history)}
        ${lastWdl ? `<div class="chart-wdl"><span><i class="wdl-dot white"></i>White ${Math.round(lastWdl.white * 100)}%</span><span><i class="wdl-dot draw"></i>Draw ${Math.round(lastWdl.draw * 100)}%</span><span><i class="wdl-dot black"></i>Black ${Math.round((lastWdl.black || 0) * 100)}%</span><small>final estimate</small></div>` : ''}
      </div>

      <div class="quality-breakdown">
        <div>
          <div class="panel-heading"><h3>Move quality</h3><span class="hint">${playerMoves.length} player moves</span></div>
          <div id="quality-bars"></div>
        </div>
        <div>
          <div class="panel-heading"><h3>Tactical signals</h3><span class="hint">engine tags</span></div>
          <div class="tag-cloud">
            ${tacticalTags.size ? [...tacticalTags].map((tag) => `<span class="pill">${escapeHtml(tag.replaceAll('_', ' '))}</span>`).join('') : '<p class="hint">No tactical tags were detected in your moves.</p>'}
          </div>
          <div class="analysis-note"><strong>Interpretation</strong><p>Centipawn loss is the search evaluation gap between your move and the engine's preferred move. Estimates are heuristic and not a FIDE accuracy score.${imported ? ' Imported games are review-only and are not counted toward level progress or the personalized model.' : ''}</p></div>
        </div>
      </div>

      <div class="analysis-moves-panel">
        <div class="panel-heading"><h3>Every move, graded</h3><span class="hint">Hover a quality badge for its label</span></div>
        <div class="analysis-move-table">
          <div class="arow head"><span>#</span><span>White</span><span>Black</span><span>Eval</span></div>
          ${renderMoveRows(game.moves)}
        </div>
      </div>
    </div>
  `;
  renderQualityBars(analysis.quality_counts, playerMoves.length);
  document.getElementById('analysis-pgn')?.addEventListener('click', downloadPgn);
}

function renderQualityBars(counts, total) {
  const el = document.getElementById('quality-bars');
  if (!total) {
    el.innerHTML = '<p class="hint">No player moves to grade.</p>';
    return;
  }
  const labels = ['Brilliant', 'Great', 'Best', 'Excellent', 'Good', 'Inaccuracy', 'Mistake', 'Blunder', 'Missed Win', 'Blind Spot', 'Unclassified'];
  el.innerHTML = labels.filter((label) => counts[label]).map((label) => {
    const value = counts[label];
    return `<div class="quality-row"><span>${label}</span><em><i style="width:${value / total * 100}%;background:${QUALITY_COLORS[label]}"></i></em><strong>${value}</strong></div>`;
  }).join('') || '<p class="hint">No graded moves yet.</p>';
}

function renderMoveRows(moves) {
  if (!moves.length) return '<div class="no-analysis" style="padding:25px"><p>No moves were recorded.</p></div>';
  const rows = [];
  for (let i = 0; i < moves.length; i += 2) {
    rows.push(rowForMove(moves[i], i + 1, moves[i + 1]));
  }
  return rows.join('');
}

function rowForMove(white, ply, black) {
  function cell(move) {
    if (!move) return '<span class="san" style="color:#414a59">—</span>';
    const quality = move.quality || 'Unclassified';
    return `<span class="arow-move"><span class="san">${escapeHtml(move.san)}</span><span class="quality-badge ${qualityClass(quality)}">${escapeHtml(quality)}</span><span class="player-tag">${move.is_player_move ? 'you' : 'AI'}</span></span>`;
  }
  function evalCell(move) {
    if (!move?.eval_cp && move?.eval_cp !== 0) return '—';
    return `${move.eval_cp > 0 ? '+' : ''}${(move.eval_cp / 100).toFixed(1)}`;
  }
  return `
    <div class="arow">
      <span>${Math.ceil(ply / 2)}</span>
      <span>${cell(white)}</span>
      <span>${cell(black)}</span>
      <span class="cpl">${evalCell(black || white)}</span>
    </div>
  `;
}

function renderEvalGraph(history) {
  const values = history.filter((item) => item.eval_cp !== null && item.eval_cp !== undefined);
  if (values.length < 2) {
    return '<div class="empty-state compact" style="padding:22px"><p>Not enough analyzed moves for an evaluation graph.</p></div>';
  }
  const width = 700;
  const height = 150;
  const mid = height / 2;
  const points = values.map((item, index) => {
    const x = (index / (values.length - 1)) * width;
    const capped = Math.max(-800, Math.min(800, item.eval_cp));
    const y = mid - (capped / 800) * (height / 2 - 8);
    return [x, y];
  });
  const path = points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  const area = `M0,${mid} L${path.replaceAll(' ', ' L')} L${width},${mid} Z`;
  return `
    <svg class="eval-graph" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-label="Evaluation graph">
      <defs>
        <linearGradient id="graphFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#d9b86c" stop-opacity=".22"/>
          <stop offset="1" stop-color="#d9b86c" stop-opacity=".01"/>
        </linearGradient>
      </defs>
      <line x1="0" y1="${mid}" x2="${width}" y2="${mid}" stroke="#303a49" stroke-width="1" stroke-dasharray="4 5"/>
      <line x1="0" y1="${mid / 2}" x2="${width}" y2="${mid / 2}" stroke="#242c39" stroke-width="1"/>
      <line x1="0" y1="${mid * 1.5}" x2="${width}" y2="${mid * 1.5}" stroke="#242c39" stroke-width="1"/>
      <path d="${area}" fill="url(#graphFill)"/>
      <polyline points="${path}" fill="none" stroke="#d9b86c" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>
      <text x="6" y="14" fill="#596375" font-size="8">+8</text>
      <text x="6" y="${height - 5}" fill="#596375" font-size="8">-8</text>
    </svg>
  `;
}

async function downloadPgn() {
  try {
    const pgn = await apiFetch(`/api/games/${currentGame.id}/pgn`);
    const blob = new Blob([pgn], { type: 'application/x-chess-pgn' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `game-${currentGame.id.slice(0, 8)}.pgn`;
    link.click();
    URL.revokeObjectURL(url);
  } catch (error) {
    toast(error.message, 'error');
  }
}

await loadGames();
