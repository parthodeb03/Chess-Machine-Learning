import { apiFetch, escapeHtml, logout, toast } from './api.js';
import { initLayout, renderError } from './layout.js';

const user = await initLayout({
  active: 'profile',
  title: 'Profile',
  subtitle: 'Identity, model, and account',
});

const heroEl = document.getElementById('profile-hero');
const statsEl = document.getElementById('profile-stats');
const summaryEl = document.getElementById('behavior-summary');
const patternsEl = document.getElementById('behavior-patterns');
const accountEl = document.getElementById('account-panel');
const historyEl = document.getElementById('model-history');

function countValues(values) {
  const counts = {};
  for (const value of values || []) counts[value] = (counts[value] || 0) + 1;
  return Object.entries(counts).sort((a, b) => b[1] - a[1]);
}

async function loadProfile() {
  try {
    const [behavior, overview, skills, modelHistory] = await Promise.all([
      apiFetch('/api/player/behavior'),
      apiFetch('/api/analytics/overview'),
      apiFetch('/api/analytics/skills'),
      apiFetch('/api/player/learning/history'),
    ]);
    const profile = overview.user;
    const stats = overview.stats;
    heroEl.innerHTML = `
      <div class="profile-hero-main">
        <span class="profile-avatar">${escapeHtml(profile.display_name.slice(0, 1).toUpperCase())}</span>
        <div>
          <span class="eyebrow">Player identity</span>
          <h2>${escapeHtml(profile.display_name)}</h2>
          <p>${escapeHtml(user.email)} · ${user.is_guest ? 'Guest session' : 'Registered account'}</p>
          <div class="profile-badges">
            <span class="pill pill-gold">Level ${stats.current_level} / 10</span>
            <span class="pill">${stats.total_games} games analyzed</span>
            ${user.is_guest ? '<span class="pill pill-purple">Guest</span>' : '<span class="pill pill-green">Saved account</span>'}
          </div>
        </div>
      </div>
      <div class="profile-hero-mark">♞</div>
    `;
    statsEl.innerHTML = [
      ['Total games', stats.total_games, `${stats.wins} wins · ${stats.draws} draws`],
      ['Win rate', `${stats.win_rate}%`, `${stats.losses} losses`],
      ['Average CPL', Math.round(stats.average_cpl), 'Lower is stronger'],
      ['Lessons', `${stats.lessons_completed}/${stats.lessons_total}`, 'Academy completion'],
    ].map(([label, value, foot]) => `<article class="panel stat-card"><div class="stat-label">${label}</div><div class="stat-value">${value}</div><div class="stat-foot">${foot}</div></article>`).join('');
    document.getElementById('model-type').textContent = behavior.model_type || 'v1';
    const data = behavior.behavior || {};
    const hasData = (data.games_analyzed || 0) > 0;
    summaryEl.innerHTML = hasData ? `
      <div class="behavior-metrics">
        <div><span>Games analyzed</span><strong>${data.games_analyzed}</strong></div>
        <div><span>Average CPL</span><strong>${Math.round(data.avg_centipawn_loss || 0)}</strong></div>
        <div><span>Blunder rate</span><strong>${data.blunder_rate || 0}%</strong></div>
        <div><span>Aggression</span><strong>${Math.round(data.style?.aggression || 0)}%</strong></div>
      </div>
      <div class="profile-skill-list">
        ${skills.skills.map((skill) => `
          <div class="profile-skill">
            <div><span>${escapeHtml(skill.label)}</span><strong>${skill.measured ? Math.round(skill.score) : '—'}</strong></div>
            <div class="progress-track ${skill.score >= 70 ? 'green' : 'blue'}"><span style="width:${skill.measured ? skill.score : 0}%"></span></div>
          </div>
        `).join('')}
      </div>
      <p class="model-note">${escapeHtml(behavior.note || skills.note)}</p>
    ` : `<div class="empty-state compact"><span class="empty-icon">◇</span><h3>No behavioral evidence yet</h3><p>Complete a game. The profile engine will extract opening habits, tactical tags, phase-specific CPL, and recurring weaknesses.</p><a class="btn btn-gold btn-sm" href="game.html">Play a game</a></div>`;

    const openingCounts = countValues(data.opening_moves).slice(0, 10);
    const tagCounts = Object.entries(data.tactical_tag_counts || {}).sort((a, b) => b[1] - a[1]).slice(0, 10);
    const qualityCounts = Object.entries(data.quality_counts || {}).sort((a, b) => b[1] - a[1]);
    patternsEl.innerHTML = hasData ? `
      <div class="pattern-block">
        <h4>Opening move frequency</h4>
        <div class="tag-cloud">${openingCounts.map(([san, count]) => `<span class="pill">${escapeHtml(san)} <b>${count}</b></span>`).join('') || '<span class="hint">No opening moves recorded.</span>'}</div>
      </div>
      <div class="pattern-block">
        <h4>Tactical tags in your moves</h4>
        <div class="tag-cloud">${tagCounts.map(([tag, count]) => `<span class="pill pill-purple">${escapeHtml(tag.replaceAll('_', ' '))} <b>${count}</b></span>`).join('') || '<span class="hint">No tactical tags yet.</span>'}</div>
      </div>
      <div class="pattern-block">
        <h4>Move quality distribution</h4>
        <div class="tag-cloud">${qualityCounts.map(([quality, count]) => `<span class="pill">${escapeHtml(quality)} <b>${count}</b></span>`).join('') || '<span class="hint">No graded moves yet.</span>'}</div>
      </div>
    ` : '<div class="empty-state compact"><p>Patterns appear after your first analyzed game.</p></div>';

    accountEl.innerHTML = user.is_guest ? `
      <div class="account-callout">
        <span class="auth-brand"><span>♞</span><p>Guest session</p></span>
        <h3>Keep your progress</h3>
        <p>Guest data lives in this browser session. Create an account to retain your games, lessons, and player model.</p>
        <button class="btn btn-gold btn-block" id="profile-signin" type="button">Sign in or create account</button>
      </div>
    ` : `
      <div class="account-info">
        <p><span>Email</span><strong>${escapeHtml(user.email)}</strong></p>
        <p><span>Username</span><strong>${escapeHtml(user.username)}</strong></p>
        <p><span>Access</span><strong>Registered</strong></p>
      </div>
      <button class="btn btn-outline btn-block" id="profile-logout" type="button">Sign out</button>
    `;
    document.getElementById('profile-signin')?.addEventListener('click', () => document.getElementById('account-chip')?.click());
    document.getElementById('profile-logout')?.addEventListener('click', logout);

    renderModelHistory(modelHistory);
  } catch (error) {
    renderError(heroEl, error, loadProfile);
  }
}

function renderModelHistory(history) {
  if (!history.models.length) {
    historyEl.innerHTML = `<div class="empty-state compact"><span class="empty-icon">◈</span><h3>No models registered</h3><p>Run the reproducible baseline training command to populate model metadata.</p><code class="command-snippet">python -m backend.machine_learning.train_models --sample-size 40000</code></div>`;
    return;
  }
  historyEl.innerHTML = `<div class="model-list">${history.models.slice(0, 5).map((model) => `
    <div class="model-row">
      <div><strong>${escapeHtml(model.name)}</strong><small>${escapeHtml(model.algorithm)} · ${model.created_at ? new Date(model.created_at).toLocaleDateString() : ''}</small></div>
      <span class="pill ${model.metrics?.top_1_accuracy ? 'pill-green' : ''}">${model.metrics?.top_1_accuracy !== undefined ? `${(model.metrics.top_1_accuracy * 100).toFixed(1)}% top-1` : 'trained'}</span>
    </div>
  `).join('')}</div>`;
}

await loadProfile();
