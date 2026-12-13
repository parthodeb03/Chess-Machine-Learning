import {
  apiFetch, ensureSession, getCachedUser, logout, escapeHtml, toast,
} from './api.js';
import { signIn, signUp } from './auth.js';
import { applyPrefs } from './prefs.js';

const ICONS = {
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  play: '<path d="M8 3h8l1.5 7H6.5L8 3Z"/><path d="M9 10h6l1 5H8l1-5Z"/><path d="M7 19h10"/><path d="M9 15v4M15 15v4"/>',
  levels: '<path d="M4 19h16"/><path d="M6 19v-5h3v5"/><path d="M11 19V9h3v10"/><path d="M16 19V4h3v15"/>',
  learning: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H11v18H6.5A2.5 2.5 0 0 1 4 18.5v-13Z"/><path d="M20 5.5A2.5 2.5 0 0 0 17.5 3H13v18h4.5a2.5 2.5 0 0 0 2.5-2.5v-13Z"/>',
  analysis: '<path d="M4 19V5"/><path d="M4 19h16"/><path d="m7 15 4-5 3 3 5-7"/>',
  progress: '<path d="M12 3v18"/><path d="M5 8l7-5 7 5"/><path d="M5 16l7 5 7-5"/>',
  profile: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4v-.2a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.6-1H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.6v-.2h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1Z"/>',
};

const NAV = [
  { id: 'dashboard', label: 'Dashboard', href: 'index.html' },
  { id: 'play', label: 'Play Chess', href: 'game.html' },
  { id: 'levels', label: 'AI Levels', href: 'levels.html' },
  { id: 'learning', label: 'Learning Academy', href: 'learning.html' },
  { id: 'analysis', label: 'Game Analysis', href: 'analysis.html' },
  { id: 'progress', label: 'My Progress', href: 'progress.html' },
  { id: 'profile', label: 'Profile', href: 'profile.html' },
  { id: 'settings', label: 'Settings', href: 'settings.html' },
];

function icon(name) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.dashboard}</svg>`;
}

function sidebarHtml(active, user) {
  const profile = user.profile;
  return `
    <div class="sidebar-inner">
      <a class="brand" href="index.html" aria-label="Adaptive Chess Intelligence home">
        <div class="brand-mark">♞</div>
        <div class="brand-copy">
          <span>ADAPTIVE</span>
          <strong>Chess Intelligence</strong>
        </div>
      </a>
      <nav class="main-nav" aria-label="Primary navigation">
        <p class="nav-label">Workspace</p>
        ${NAV.slice(0, 6).map((item) => `
          <a class="nav-item ${active === item.id ? 'active' : ''}" href="${item.href}">
            ${icon(item.id)}<span>${item.label}</span>
            ${active === item.id ? '<i class="nav-marker"></i>' : ''}
          </a>
        `).join('')}
        <p class="nav-label nav-label-spaced">Account</p>
        ${NAV.slice(6).map((item) => `
          <a class="nav-item ${active === item.id ? 'active' : ''}" href="${item.href}">
            ${icon(item.id)}<span>${item.label}</span>
            ${active === item.id ? '<i class="nav-marker"></i>' : ''}
          </a>
        `).join('')}
      </nav>
      <div class="sidebar-footer">
        <div class="level-mini">
          <div class="level-mini-top"><span>Current level</span><strong>${profile?.current_level || 1}<small>/10</small></strong></div>
          <div class="progress-track"><span style="width:${(profile?.current_level || 1) * 10}%"></span></div>
          <p>${profile?.total_games || 0} games · ${profile?.wins || 0} wins</p>
        </div>
        <button class="account-chip" id="account-chip" type="button">
          <span class="avatar">${escapeHtml(user.username.slice(0, 1).toUpperCase())}</span>
          <span class="account-copy">
            <strong>${escapeHtml(user.username)}</strong>
            <small>${user.is_guest ? 'Guest session' : 'Signed in'}</small>
          </span>
          <span class="account-chevron">›</span>
        </button>
      </div>
    </div>
  `;
}

function topbarHtml(title, subtitle, user) {
  return `
    <button class="icon-btn mobile-menu" id="mobile-menu" type="button" aria-label="Open navigation">
      ${icon('dashboard')}
    </button>
    <div class="topbar-title">
      <p>${escapeHtml(subtitle || 'Adaptive Chess Intelligence')}</p>
      <h1>${escapeHtml(title)}</h1>
    </div>
    <div class="topbar-actions">
      <span class="engine-pill" id="engine-pill"><i></i><span>Checking engine…</span></span>
      <a class="icon-btn" href="settings.html" aria-label="Settings">${icon('settings')}</a>
      <button class="avatar avatar-sm" id="topbar-avatar" type="button" aria-label="Account">${escapeHtml(user.username.slice(0, 1).toUpperCase())}</button>
    </div>
  `;
}

function authModalHtml(user) {
  return `
    <div class="modal-backdrop" id="auth-modal" hidden>
      <div class="modal auth-modal" role="dialog" aria-modal="true" aria-labelledby="auth-title">
        <button class="modal-close" id="auth-close" type="button" aria-label="Close">×</button>
        <div class="auth-brand"><span>♞</span><p>Adaptive Chess Intelligence</p></div>
        <h2 id="auth-title">${user?.is_guest ? 'Save your progress' : 'Account'}</h2>
        <p class="modal-subtitle">${user?.is_guest ? 'Create an account or sign in to keep your profile across sessions.' : 'Manage your session and personal chess profile.'}</p>
        <div class="segmented" role="tablist">
          <button class="segmented-btn active" data-auth-tab="login" type="button">Sign in</button>
          <button class="segmented-btn" data-auth-tab="register" type="button">Create account</button>
        </div>
        <form id="login-form" class="auth-form" novalidate>
          <label>Email<input name="email" type="email" autocomplete="email" placeholder="you@example.com"></label>
          <label>Password<input name="password" type="password" autocomplete="current-password" placeholder="••••••••"></label>
          <button class="btn btn-gold btn-block" type="submit">Sign in</button>
        </form>
        <form id="register-form" class="auth-form" hidden novalidate>
          <label>Email<input name="email" type="email" autocomplete="email" placeholder="you@example.com"></label>
          <label>Username<input name="username" type="text" autocomplete="username" maxlength="40" placeholder="Your name"></label>
          <label>Password<input name="password" type="password" autocomplete="new-password" placeholder="At least 8 characters"></label>
          <button class="btn btn-gold btn-block" type="submit">Create account</button>
        </form>
        <p class="auth-error" id="auth-error"></p>
        <div class="auth-alt">
          ${user?.is_guest ? '<span>Continue as guest</span><button type="button" id="guest-continue">Keep playing</button>' : '<button type="button" id="logout-btn">Sign out</button>'}
        </div>
      </div>
    </div>
  `;
}

export async function initLayout({ active = 'dashboard', title = 'Dashboard', subtitle = '' } = {}) {
  applyPrefs();
  let user;
  try {
    user = await ensureSession();
  } catch (error) {
    document.body.innerHTML = `<div class="fatal-error"><h1>Connection unavailable</h1><p>${escapeHtml(error.message)}</p><p>Start the API with <code>uvicorn backend.main:app</code> and reload.</p></div>`;
    throw error;
  }
  const sidebar = document.getElementById('sidebar');
  if (sidebar) sidebar.innerHTML = sidebarHtml(active, user);
  const topbar = document.getElementById('topbar');
  if (topbar) topbar.innerHTML = topbarHtml(title, subtitle, user);
  document.body.classList.add('layout-ready');

  let backdrop = document.querySelector('.mobile-backdrop');
  if (!backdrop) {
    backdrop = document.createElement('div');
    backdrop.className = 'mobile-backdrop';
    document.body.appendChild(backdrop);
  }
  const toggleMenu = () => {
    sidebar?.classList.toggle('open');
    backdrop.classList.toggle('show');
  };
  document.getElementById('mobile-menu')?.addEventListener('click', toggleMenu);
  backdrop.addEventListener('click', toggleMenu);

  document.body.insertAdjacentHTML('beforeend', authModalHtml(user));
  const modal = document.getElementById('auth-modal');
  const openAuth = () => { modal.hidden = false; document.body.classList.add('modal-open'); };
  const closeAuth = () => { modal.hidden = true; document.body.classList.remove('modal-open'); };
  document.getElementById('account-chip')?.addEventListener('click', () => {
    if (user.is_guest) openAuth(); else location.href = 'profile.html';
  });
  document.getElementById('topbar-avatar')?.addEventListener('click', () => {
    if (user.is_guest) openAuth(); else location.href = 'profile.html';
  });
  document.getElementById('auth-close')?.addEventListener('click', closeAuth);
  modal?.addEventListener('click', (event) => { if (event.target === modal) closeAuth(); });
  document.getElementById('guest-continue')?.addEventListener('click', closeAuth);
  document.getElementById('logout-btn')?.addEventListener('click', logout);
  modal?.querySelectorAll('[data-auth-tab]').forEach((button) => {
    button.addEventListener('click', () => {
      modal.querySelectorAll('[data-auth-tab]').forEach((b) => b.classList.toggle('active', b === button));
      document.getElementById('login-form').hidden = button.dataset.authTab !== 'login';
      document.getElementById('register-form').hidden = button.dataset.authTab !== 'register';
      document.getElementById('auth-error').textContent = '';
    });
  });
  document.getElementById('login-form')?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const errorEl = document.getElementById('auth-error');
    const submit = form.querySelector('button[type="submit"]');
    errorEl.textContent = '';
    submit.disabled = true;
    try {
      await signIn({ email: form.email.value, password: form.password.value });
      toast('Signed in successfully', 'success');
      location.reload();
    } catch (error) {
      errorEl.textContent = error.message;
      submit.disabled = false;
    }
  });
  document.getElementById('register-form')?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const errorEl = document.getElementById('auth-error');
    const submit = form.querySelector('button[type="submit"]');
    errorEl.textContent = '';
    submit.disabled = true;
    try {
      await signUp({
        email: form.email.value,
        username: form.username.value,
        password: form.password.value,
      });
      toast('Account created', 'success');
      location.reload();
    } catch (error) {
      errorEl.textContent = error.message;
      submit.disabled = false;
    }
  });

  apiFetch('/api/health').then((health) => {
    const pill = document.getElementById('engine-pill');
    if (!pill) return;
    pill.innerHTML = health.stockfish_available
      ? '<i class="online"></i><span>Stockfish ready</span>'
      : '<i class="offline"></i><span>Search fallback</span>';
    pill.title = health.stockfish_available ? 'Stockfish UCI binary detected' : 'Stockfish binary not found; alpha-beta fallback is active';
  }).catch(() => {});

  return user;
}

export function renderError(container, error, retry) {
  const el = typeof container === 'string' ? document.querySelector(container) : container;
  if (!el) return;
  el.innerHTML = `
    <div class="empty-state error-state">
      <span class="empty-icon">!</span>
      <h3>Something went wrong</h3>
      <p>${escapeHtml(error?.message || 'Unable to load this view.')}</p>
      <button class="btn btn-outline" type="button" id="retry-view">Try again</button>
    </div>
  `;
  el.querySelector('#retry-view')?.addEventListener('click', retry);
}

export function skeleton(container, rows = 3) {
  const el = typeof container === 'string' ? document.querySelector(container) : container;
  if (el) el.innerHTML = Array.from({ length: rows }, () => '<div class="skeleton skeleton-card"></div>').join('');
}

export function userCached() {
  return getCachedUser();
}
