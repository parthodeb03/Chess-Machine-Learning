import { apiFetch, escapeHtml, logout, toast } from './api.js';
import { initLayout } from './layout.js';
import { loadPrefs, savePrefs } from './prefs.js';
import { ChessBoard } from './chessboard.js';

const user = await initLayout({
  active: 'settings',
  title: 'Settings',
  subtitle: 'Workspace preferences',
});

const prefs = loadPrefs();
const boardSettings = document.getElementById('board-settings');
const experienceSettings = document.getElementById('experience-settings');
const accountEl = document.getElementById('settings-account');
const statusEl = document.getElementById('system-status');

function toggleRow(id, label, description, checked) {
  return `
    <label class="setting-row" for="${id}">
      <span><strong>${label}</strong><small>${description}</small></span>
      <input class="switch-input" type="checkbox" id="${id}" ${checked ? 'checked' : ''}>
      <span class="switch" aria-hidden="true"></span>
    </label>
  `;
}

boardSettings.innerHTML = `
  <div class="setting-row">
    <span><strong>Board theme</strong><small>Choose the square palette used by every chessboard.</small></span>
  </div>
  <div class="theme-grid">
    ${[
      ['sage', 'Sage', 'linear-gradient(135deg,#d8d0bd 50%,#7f8c76 50%)'],
      ['walnut', 'Walnut', 'linear-gradient(135deg,#e0cfb5 50%,#8e6850 50%)'],
      ['slate', 'Slate', 'linear-gradient(135deg,#c8cfda 50%,#66768c 50%)'],
    ].map(([value, label, colors]) => `
      <label class="theme-option ${prefs.boardTheme === value ? 'active' : ''}" data-theme="${value}">
        <span class="theme-preview" style="background:${colors}"><i>♞</i></span>
        <span>${label}</span>
        <input type="radio" name="boardTheme" value="${value}" ${prefs.boardTheme === value ? 'checked' : ''}>
      </label>
    `).join('')}
  </div>
  <div class="settings-preview-row">
    <div><strong>Live preview</strong><small>Preference changes are broadcast to every subscribed board.</small></div>
    <div id="prefs-preview" class="settings-board-preview"></div>
  </div>
  ${toggleRow('coordinates', 'Board coordinates', 'Show file and rank labels around the board.', prefs.coordinates)}
`;
new ChessBoard('#prefs-preview', {
  fen: 'r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQK2R w KQkq - 0 1',
  interactive: false,
});

experienceSettings.innerHTML = `
  ${toggleRow('animations', 'Interface animations', 'Allow subtle transitions, reveals, and board motion.', prefs.animations)}
  <div class="setting-row static">
    <span><strong>Analysis estimates</strong><small>Win probabilities are heuristic estimates, not calibrated outcome probabilities. This label is always visible.</small></span>
    <span class="pill pill-gold">Active</span>
  </div>
`;

boardSettings.querySelectorAll('input[type="radio"][name="boardTheme"]').forEach((input) => {
  input.addEventListener('change', () => {
    prefs.boardTheme = input.value;
    savePrefs(prefs);
    boardSettings.querySelectorAll('.theme-option').forEach((option) => option.classList.toggle('active', option.dataset.theme === input.value));
    toast(`Board theme set to ${input.value}`, 'success');
  });
});
document.getElementById('coordinates').addEventListener('change', (event) => {
  prefs.coordinates = event.target.checked;
  savePrefs(prefs);
});
document.getElementById('animations').addEventListener('change', (event) => {
  prefs.animations = event.target.checked;
  savePrefs(prefs);
});

accountEl.innerHTML = `
  <div class="settings-account-row">
    <span class="avatar">${escapeHtml(user.username.slice(0, 1).toUpperCase())}</span>
    <div><strong>${escapeHtml(user.username)}</strong><small>${escapeHtml(user.email)}</small></div>
    <span class="pill ${user.is_guest ? 'pill-purple' : 'pill-green'}">${user.is_guest ? 'Guest' : 'Signed in'}</span>
  </div>
  ${user.is_guest
    ? '<button class="btn btn-gold btn-block" id="settings-signin" type="button">Save progress with an account</button>'
    : '<button class="btn btn-outline btn-block" id="settings-logout" type="button">Sign out</button>'}
`;
document.getElementById('settings-signin')?.addEventListener('click', () => document.getElementById('account-chip')?.click());
document.getElementById('settings-logout')?.addEventListener('click', logout);

apiFetch('/api/health').then((health) => {
  statusEl.innerHTML = `
    <div class="status-list">
      <div><span>API service</span><strong><i class="status-dot"></i>Online</strong></div>
      <div><span>Database</span><strong>${escapeHtml(health.database)}</strong></div>
      <div><span>Stockfish</span><strong class="${health.stockfish_available ? 'ok' : ''}">${health.stockfish_available ? 'Available' : 'Fallback'}</strong></div>
      <div><span>Environment</span><strong>${escapeHtml(health.environment)}</strong></div>
    </div>
    <a class="btn btn-outline btn-sm btn-block" href="/docs" target="_blank" rel="noopener">Open API documentation ↗</a>
  `;
}).catch((error) => {
  statusEl.innerHTML = `<div class="empty-state compact"><p>${escapeHtml(error.message)}</p></div>`;
});

document.getElementById('reset-prefs').addEventListener('click', () => {
  savePrefs({ coordinates: true, animations: true, hints: true, boardTheme: 'sage' });
  toast('Display preferences reset', 'success');
  setTimeout(() => location.reload(), 450);
});
