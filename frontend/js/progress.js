import { apiFetch, escapeHtml, toast } from './api.js';
import { initLayout, renderError } from './layout.js';

await initLayout({
  active: 'progress',
  title: 'My Progress',
  subtitle: 'Measured chess development',
});

const statsEl = document.getElementById('progress-stats');
const skillsEl = document.getElementById('progress-skills');
const phaseEl = document.getElementById('phase-breakdown');
const chartEl = document.getElementById('cpl-chart');
const lessonsEl = document.getElementById('lesson-progress');
const recsEl = document.getElementById('progress-recommendations');

function statCard(label, value, suffix, foot) {
  return `<article class="panel stat-card"><div class="stat-label">${label}</div><div class="stat-value">${value}${suffix ? `<small>${suffix}</small>` : ''}</div><div class="stat-foot">${foot}</div></article>`;
}

async function loadProgress() {
  try {
    const [overview, skills, timeline, learning, recommendations] = await Promise.all([
      apiFetch('/api/analytics/overview'),
      apiFetch('/api/analytics/skills'),
      apiFetch('/api/analytics/timeline'),
      apiFetch('/api/learning/progress'),
      apiFetch('/api/learning/recommendations'),
    ]);
    const s = overview.stats;
    statsEl.innerHTML = [
      statCard('Current level', s.current_level, '/10', `${s.levels_completed} levels cleared`),
      statCard('Average CPL', Math.round(s.average_cpl), '', `${s.total_games} analyzed games`),
      statCard('Win rate', s.win_rate, '%', `${s.wins}W · ${s.draws}D · ${s.losses}L`),
      statCard('Academy', `${learning.completed_lessons}`, `/${learning.total_lessons}`, `${learning.percent}% complete`),
    ].join('');
    renderSkills(skills);
    renderPhases(skills.phase_average_cpl || {});
    renderCplChart(timeline.games);
    renderLessonProgress(learning.by_category);
    renderRecommendations(recommendations.recommendations);
  } catch (error) {
    renderError(statsEl, error, loadProgress);
  }
}

function renderSkills(data) {
  const labels = {
    attacking: 'Attack', defense: 'Defense', tactics: 'Tactics',
    openings: 'Openings', endgames: 'Endgames', positional: 'Position',
  };
  skillsEl.innerHTML = `<div class="skill-list wide">${data.skills.map((skill) => `
    <div class="skill-row">
      <div class="skill-row-head"><span>${escapeHtml(labels[skill.key] || skill.label)}</span><strong>${skill.measured ? Math.round(skill.score) : '—'}<small>${skill.measured ? '/100' : 'unmeasured'}</small></strong></div>
      <div class="progress-track ${skill.score >= 70 ? 'green' : skill.score < 45 && skill.measured ? 'red' : 'blue'}"><span style="width:${skill.measured ? skill.score : 0}%"></span></div>
    </div>
  `).join('')}</div><p class="model-note">${escapeHtml(data.note)}</p>`;
}

function renderPhases(phases) {
  const labels = { opening: 'Opening', middlegame: 'Middlegame', endgame: 'Endgame' };
  const entries = Object.keys(labels).map((key) => [key, phases[key]]);
  const max = Math.max(1, ...entries.map(([, value]) => value || 0));
  phaseEl.innerHTML = `<div class="phase-list">${entries.map(([key, value]) => `
    <div class="phase-row">
      <div><span>${labels[key]}</span><strong>${value !== undefined ? `${value} cp` : '—'}</strong></div>
      <div class="phase-track"><i style="width:${value !== undefined ? Math.max(4, (value / max) * 100) : 0}%"></i></div>
    </div>
  `).join('')}</div><p class="model-note">Phases use the fullmove number and remaining non-king material. A lower value is better.</p>`;
}

function renderCplChart(games) {
  if (!games.length) {
    chartEl.innerHTML = '<div class="empty-state compact"><span class="empty-icon">▲</span><h3>No trend yet</h3><p>Complete games to plot your centipawn-loss trend.</p></div>';
    return;
  }
  const values = games.map((game) => game.average_cpl);
  const max = Math.max(40, ...values) * 1.2;
  const width = 640;
  const height = 190;
  const padding = { left: 34, right: 12, top: 15, bottom: 24 };
  const innerW = width - padding.left - padding.right;
  const innerH = height - padding.top - padding.bottom;
  const points = games.map((game, index) => {
    const x = padding.left + (index / Math.max(1, games.length - 1)) * innerW;
    const y = padding.top + innerH - (game.average_cpl / max) * innerH;
    return { x, y, game };
  });
  const path = points.map((point) => `${point.x},${point.y}`).join(' ');
  const area = `M${padding.left},${padding.top + innerH} L${path.replaceAll(' ', ' L')} L${points.at(-1).x},${padding.top + innerH} Z`;
  chartEl.innerHTML = `
    <div class="progress-chart">
      <svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none">
        <defs><linearGradient id="cplFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#78b892" stop-opacity=".2"/><stop offset="1" stop-color="#78b892" stop-opacity="0"/></linearGradient></defs>
        ${[0, .5, 1].map((fraction) => `<line x1="${padding.left}" y1="${padding.top + innerH * fraction}" x2="${width - padding.right}" y2="${padding.top + innerH * fraction}" stroke="#252d3a" stroke-width="1" stroke-dasharray="3 5"/><text x="4" y="${padding.top + innerH * fraction + 3}" fill="#5b6474" font-size="8">${Math.round(max * (1 - fraction))}</text>`).join('')}
        <path d="${area}" fill="url(#cplFill)"/>
        <polyline points="${path}" fill="none" stroke="#78b892" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>
        ${points.map((point) => `<circle cx="${point.x}" cy="${point.y}" r="3.2" fill="#10151d" stroke="#78b892" stroke-width="1.5"><title>Level ${point.game.level}: ${point.game.average_cpl} CPL</title></circle>`).join('')}
        <text x="${padding.left}" y="${height - 5}" fill="#5b6474" font-size="8">earlier</text>
        <text x="${width - padding.right}" y="${height - 5}" text-anchor="end" fill="#5b6474" font-size="8">latest</text>
      </svg>
      <div class="chart-legend"><span><i style="background:#78b892"></i>Average CPL per game</span><span>${games.length} completed games</span></div>
    </div>
  `;
}

function renderLessonProgress(categories) {
  lessonsEl.innerHTML = categories.map((category) => `
    <div class="lesson-progress-row">
      <div><span>${escapeHtml(category.title)}</span><small>${category.completed}/${category.total}</small></div>
      <div class="progress-track green"><span style="width:${category.percent}%"></span></div>
      <strong>${category.percent}%</strong>
    </div>
  `).join('');
}

function renderRecommendations(items) {
  if (!items.length) {
    recsEl.innerHTML = '<div class="empty-state compact"><span class="empty-icon">♜</span><p>No recommendations available yet. Play a game or complete lessons to refresh them.</p></div>';
    return;
  }
  recsEl.innerHTML = items.map((item, index) => `
    <button class="progress-rec panel" data-lesson="${item.lesson}" type="button">
      <span class="rec-index">0${index + 1}</span>
      <span class="rec-category">${escapeHtml(item.category_title)}</span>
      <strong>${escapeHtml(item.title)}</strong>
      <p>${escapeHtml(item.reason)}</p>
      <span class="rec-link">Open lesson →</span>
    </button>
  `).join('');
  recsEl.querySelectorAll('[data-lesson]').forEach((button) => {
    button.addEventListener('click', () => { location.href = `learning.html?lesson=${encodeURIComponent(button.dataset.lesson)}`; });
  });
}

await loadProgress();
