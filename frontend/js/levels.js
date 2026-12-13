import { apiFetch, escapeHtml, toast } from './api.js';
import { initLayout, renderError } from './layout.js';

await initLayout({
  active: 'levels',
  title: 'AI Levels',
  subtitle: 'Progressive adaptive opponents',
});

const grid = document.getElementById('levels-grid');
const summary = document.getElementById('levels-summary');

const GLYPHS = ['♙', '♘', '♗', '♖', '♕', '♔', '♞', '♛', '♜', '♚'];

let chosenSide = 'white';
const sideNote = document.getElementById('side-note');
document.querySelectorAll('[data-side]').forEach((button) => {
  button.addEventListener('click', () => {
    chosenSide = button.dataset.side;
    document.querySelectorAll('[data-side]').forEach((b) => b.classList.toggle('active', b === button));
    if (sideNote) sideNote.textContent = chosenSide === 'black' ? 'AI plays White and moves first. You reply as Black.' : 'You move first as White.';
  });
});

function statusLabel(status) {
  return status === 'completed' ? 'Completed' : status === 'available' ? 'Unlocked' : 'Locked';
}

async function loadLevels() {
  grid.innerHTML = '<div class="skeleton skeleton-card"></div>'.repeat(6);
  try {
    const [data, games] = await Promise.all([apiFetch('/api/levels'), apiFetch('/api/games?limit=40')]);
    const activeByLevel = new Map(
      games.games.filter((game) => game.status === 'in_progress').map((game) => [game.level, game])
    );
    const completed = data.levels.filter((level) => level.status === 'completed').length;
    summary.innerHTML = `
      <div class="levels-summary-card"><span>Current tier</span><strong>${data.current_level}<small>/10</small></strong></div>
      <div class="levels-summary-card"><span>Cleared</span><strong>${completed}<small>/10</small></strong></div>
      <div class="levels-summary-card"><span>Highest unlocked</span><strong>${data.highest_unlocked}<small>/10</small></strong></div>
      <div class="levels-summary-card wide"><span>Engine status</span><strong class="${data.stockfish_available ? 'engine-ok' : ''}">${data.stockfish_available ? 'Stockfish online' : 'Search fallback'}</strong><p>${data.stockfish_available ? 'Level 10 uses the UCI engine at depth and time limits.' : 'Place a Stockfish binary at stockfish/stockfish.exe for Level 10.'}</p></div>
    `;
    grid.innerHTML = data.levels.map((level) => {
      const activeGame = activeByLevel.get(level.id);
      const locked = level.status === 'locked';
      const btnLabel = activeGame ? 'Resume game' : level.status === 'completed' ? 'Replay level' : 'Begin game';
      return `
        <article class="level-card panel ${level.status} ${activeGame ? 'has-active' : ''}">
          <div class="level-card-top">
            <span class="level-glyph">${GLYPHS[level.id - 1]}</span>
            <span class="level-index">LEVEL ${String(level.id).padStart(2, '0')}</span>
            <span class="pill ${level.status === 'completed' ? 'pill-green' : level.status === 'available' ? 'pill-gold' : ''}">${statusLabel(level.status)}${activeGame ? ' · In play' : ''}</span>
          </div>
          <div class="level-card-body">
            <h3>${escapeHtml(level.title)}</h3>
            <p class="level-algorithm">${escapeHtml(level.algorithm)}</p>
            <p class="level-description">${escapeHtml(level.description)}</p>
            <div class="level-config-tags">
              <span>${level.search_depth ? `${level.search_depth}-ply search` : 'policy only'}</span>
              ${level.uses_policy ? '<span>ML policy</span>' : ''}
              ${level.uses_stockfish ? '<span>UCI engine</span>' : ''}
              ${level.adaptive ? '<span>Adaptive</span>' : ''}
            </div>
            <div class="level-performance">
              <div><span>Attempts</span><strong>${level.attempts}</strong></div>
              <div><span>Wins</span><strong>${level.wins}</strong></div>
              <div><span>Losses</span><strong>${level.losses}</strong></div>
              <div><span>Draws</span><strong>${level.draws}</strong></div>
            </div>
            <div class="level-card-foot">
              <button class="btn ${locked ? 'btn-outline' : level.status === 'completed' ? 'btn-outline' : 'btn-gold'} ${locked ? 'locked-btn' : ''}" data-level="${level.id}" ${locked ? 'disabled' : ''}>
                ${locked ? 'Win previous level to unlock' : `${btnLabel} <span>→</span>`}
              </button>
              ${level.best_result ? `<span class="best-result">Best: ${escapeHtml(level.best_result)}</span>` : '<span class="best-result no-result">No result yet</span>'}
            </div>
          </div>
        </article>
      `;
    }).join('');
    grid.querySelectorAll('button[data-level]').forEach((button) => {
      button.addEventListener('click', () => startLevel(Number(button.dataset.level), activeByLevel));
    });
  } catch (error) {
    renderError(grid, error, loadLevels);
  }
}

async function startLevel(level, activeByLevel) {
  const active = activeByLevel.get(level);
  if (active) {
    location.href = `game.html?id=${active.id}`;
    return;
  }
  const button = grid.querySelector(`button[data-level="${level}"]`);
  if (button) { button.disabled = true; button.textContent = 'Preparing…'; }
  try {
    const game = await apiFetch('/api/games', {
      method: 'POST',
      body: JSON.stringify({ level, player_color: chosenSide }),
    });
    location.href = `game.html?id=${game.id}`;
  } catch (error) {
    toast(error.message, 'error');
    if (button) { button.disabled = false; button.innerHTML = 'Begin game →'; }
  }
}

await loadLevels();
