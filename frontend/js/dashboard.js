import { apiFetch, escapeHtml, formatDate, resultLabel, toast } from './api.js';
import { initLayout, renderError } from './layout.js';

const user = await initLayout({
  active: 'dashboard',
  title: 'Dashboard',
  subtitle: 'Your chess intelligence workspace',
});

const statsEl = document.getElementById('dashboard-stats');

function statCard(label, value, suffix, foot, icon = '◈') {
  return `
    <article class="panel stat-card">
      <div class="stat-label"><span>${icon}</span>${label}</div>
      <div class="stat-value">${value}${suffix ? `<small>${suffix}</small>` : ''}</div>
      <div class="stat-foot">${foot}</div>
    </article>
  `;
}

function skillBar(label, value, measured) {
  const score = Math.round(value);
  return `
    <div class="skill-row">
      <div class="skill-row-head"><span>${label}</span><strong>${measured ? score : '—'}<small>${measured ? '/100' : 'unmeasured'}</small></strong></div>
      <div class="progress-track ${score >= 70 ? 'green' : score < 45 && measured ? '' : 'blue'}"><span style="width:${measured ? score : 0}%"></span></div>
    </div>
  `;
}

function levelRail(levels, current) {
  return `
    <div class="level-rail">
      ${levels.map((level) => {
        const completed = level.status === 'completed';
        const available = level.status === 'available';
        const active = level.id === current;
        return `
          <a class="rail-node ${completed ? 'completed' : ''} ${available ? 'available' : ''} ${active ? 'current' : ''}" href="${level.status === 'locked' ? 'levels.html' : `game.html?level=${level.id}`}" title="${escapeHtml(level.title)} — ${escapeHtml(level.algorithm)}">
            <span class="rail-dot">${completed ? '✓' : level.id}</span>
            <strong>${escapeHtml(level.title)}</strong>
            <small>${completed ? 'Cleared' : available ? (active ? 'Current' : 'Unlocked') : 'Locked'}</small>
          </a>
        `;
      }).join('')}
    </div>
    <div class="journey-foot">
      <p><span class="status-dot"></span> Level ${current} active · ${levels.filter(l => l.status === 'completed').length} of 10 cleared</p>
      <span class="hint">Win to advance</span>
    </div>
  `;
}

function recentGames(games) {
  if (!games.length) {
    return `<div class="empty-state"><span class="empty-icon">♟</span><h3>No games yet</h3><p>Start at Level 1 and the AI will begin building your player model after the first game.</p><a class="btn btn-gold btn-sm" href="game.html">Play first game</a></div>`;
  }
  return `<div class="game-list">${games.map((game) => {
    const imported = game.source === 'pgn';
    const playerWon = game.status === 'white_win';
    const playerLost = game.status === 'black_win';
    const resultText = game.status === 'draw' ? 'Draw' : playerWon ? 'Victory' : playerLost ? 'Defeat' : resultLabel(game.status);
    const resultClass = game.status === 'draw' ? 'draw' : playerWon ? 'win' : playerLost ? 'loss' : 'open';
    return `
      <a class="game-row" href="${game.status === 'in_progress' ? `game.html?id=${game.id}` : `analysis.html?game=${game.id}`}">
        <span class="game-level">${imported ? 'PGN' : `L${game.level}`}</span>
        <span class="game-row-main"><strong>${imported ? 'Imported PGN' : `AI Level ${game.level}`}</strong><small>${formatDate(game.started_at, true)} · ${game.move_count} moves</small></span>
        <span class="game-result ${resultClass}">${resultText}</span>
        <span class="game-arrow">→</span>
      </a>
    `;
  }).join('')}</div>`;
}

function recommendationCards(items) {
  if (!items.length) {
    return `<div class="empty-state"><span class="empty-icon">♜</span><h3>Academy recommendations</h3><p>Play a game to generate lesson recommendations from your weaknesses.</p><a class="btn btn-outline btn-sm" href="learning.html">Browse lessons</a></div>`;
  }
  return `<div class="rec-list">${items.map((item, index) => `
    <a class="rec-row" href="learning.html?lesson=${encodeURIComponent(item.lesson)}">
      <span class="rec-index">0${index + 1}</span>
      <span class="rec-copy"><strong>${escapeHtml(item.title)}</strong><small>${escapeHtml(item.category_title)} · ${escapeHtml(item.reason)}</small></span>
      <span class="pill ${item.skill_score < 45 ? 'pill-red' : 'pill-gold'}">${Math.round(item.skill_score)}/100</span>
    </a>
  `).join('')}</div>`;
}

async function loadDashboard() {
  statsEl.innerHTML = '<div class="skeleton skeleton-card"></div>'.repeat(4);
  try {
    const [overview, skills, levels, recommendations, games] = await Promise.all([
      apiFetch('/api/analytics/overview'),
      apiFetch('/api/analytics/skills'),
      apiFetch('/api/levels'),
      apiFetch('/api/learning/recommendations'),
      apiFetch('/api/games?limit=5'),
    ]);
    const stats = overview.stats;
    const activeGame = games.games.find((game) => game.status === 'in_progress');
    if (activeGame) {
      const button = document.getElementById('continue-btn');
      button.href = `game.html?id=${activeGame.id}`;
      button.innerHTML = `Resume level ${activeGame.level} <span>→</span>`;
    } else {
      document.getElementById('continue-btn').href = `game.html?level=${stats.highest_unlocked}`;
    }
    statsEl.innerHTML = [
      statCard('Total games', stats.total_games, '', `${stats.wins}W · ${stats.draws}D · ${stats.losses}L`, '♟'),
      statCard('Win rate', stats.win_rate, '%', stats.total_games ? 'Across all completed games' : 'Play a game to measure', '◈'),
      statCard('Average CPL', Math.round(stats.average_cpl), '', 'Centipawn loss per analyzed move', '△'),
      statCard('Academy', `${stats.lessons_completed}/${stats.lessons_total}`, '', `${stats.levels_completed}/10 levels completed`, '♜'),
    ].join('');

    document.getElementById('level-journey').innerHTML = levelRail(levels.levels, stats.current_level);
    const measuredSkills = skills.skills.filter((skill) => skill.measured);
    document.getElementById('skill-snapshot').innerHTML = measuredSkills.length
      ? `<div class="skill-list">${skills.skills.map((skill) => skillBar(skill.label, skill.score, skill.measured)).join('')}</div>
         <p class="model-note">${escapeHtml(skills.note)}</p>`
      : `<div class="empty-state compact"><span class="empty-icon">◇</span><h3>Model warming up</h3><p>Complete a game to establish your first measured skill profile.</p></div>`;
    document.getElementById('recent-games').innerHTML = recentGames(games.games);
    document.getElementById('recommendations').innerHTML = recommendationCards(recommendations.recommendations);
  } catch (error) {
    renderError(statsEl, error, loadDashboard);
    toast(error.message, 'error');
  }
}

const pgnModal = document.getElementById('pgn-modal');
const pgnForm = document.getElementById('pgn-form');
const pgnError = document.getElementById('pgn-error');
const pgnSubmit = document.getElementById('pgn-submit');

function openPgnModal() {
  pgnError.hidden = true;
  pgnError.textContent = '';
  pgnModal.hidden = false;
  document.getElementById('pgn-text').focus();
}

function closePgnModal() {
  if (pgnSubmit.disabled) return;
  pgnModal.hidden = true;
}

document.getElementById('import-pgn-open')?.addEventListener('click', openPgnModal);
document.getElementById('import-pgn-inline')?.addEventListener('click', openPgnModal);
document.getElementById('pgn-cancel')?.addEventListener('click', closePgnModal);
pgnModal?.addEventListener('click', (event) => { if (event.target === pgnModal) closePgnModal(); });
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !pgnModal?.hidden) closePgnModal();
});

pgnForm?.addEventListener('submit', async (event) => {
  event.preventDefault();
  const pgn = document.getElementById('pgn-text').value.trim();
  if (!pgn) {
    pgnError.textContent = 'Paste a PGN before importing.';
    pgnError.hidden = false;
    return;
  }
  pgnError.hidden = true;
  pgnSubmit.disabled = true;
  pgnSubmit.textContent = 'Validating & grading…';
  try {
    const game = await apiFetch('/api/games/import-pgn', {
      method: 'POST',
      body: JSON.stringify({ pgn, player_color: document.getElementById('pgn-color').value }),
    });
    toast(`Imported ${game.moves.length} plies`, 'success');
    location.href = `analysis.html?game=${game.id}`;
  } catch (error) {
    pgnError.textContent = error.message;
    pgnError.hidden = false;
  } finally {
    pgnSubmit.disabled = false;
    pgnSubmit.textContent = 'Import & analyze';
  }
});

await loadDashboard();
