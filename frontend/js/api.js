const TOKEN_KEY = 'aci_token';
const USER_KEY = 'aci_user';
const API_BASE = location.protocol === 'file:' || (location.port && location.port !== '8000')
  ? 'http://127.0.0.1:8000'
  : '';

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getCachedUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null');
  } catch {
    return null;
  }
}

function setSession(payload) {
  localStorage.setItem(TOKEN_KEY, payload.access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(payload.user));
  return payload.user;
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data);
    } catch {

    }
    if (response.status === 401) clearSession();
    throw new ApiError(detail, response.status, detail);
  }
  if (response.status === 204) return null;
  const type = response.headers.get('content-type') || '';
  return type.includes('application/json') ? response.json() : response.text();
}

export async function ensureSession() {
  const token = getToken();
  if (token) {
    try {
      const user = await apiFetch('/api/auth/profile');
      localStorage.setItem(USER_KEY, JSON.stringify(user));
      return user;
    } catch (error) {
      if (error.status !== 401) throw error;
    }
  }
  location.replace('splash.html');
  return new Promise(() => {});
}

export async function createGuest() {
  const response = await fetch(`${API_BASE}/api/auth/guest`, { method: 'POST' });
  if (!response.ok) throw new ApiError('Could not start a guest session', response.status);
  return setSession(await response.json());
}

export async function login(email, password) {
  const response = await fetch(`${API_BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new ApiError(data.detail || 'Login failed', response.status);
  }
  return setSession(await response.json());
}

export async function register(email, username, password) {
  const response = await fetch(`${API_BASE}/api/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, username, password }),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new ApiError(data.detail || 'Registration failed', response.status);
  }
  return setSession(await response.json());
}

export function logout() {
  clearSession();
  location.href = 'splash.html';
}

export function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

export function formatDate(value, withTime = false) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString(undefined, {
    month: 'short', day: 'numeric',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  });
}

export function qualityClass(quality) {
  return `q-${String(quality || 'unclassified').toLowerCase().replaceAll(' ', '-')}`;
}

export function resultLabel(status) {
  const labels = {
    in_progress: 'In progress',
    white_win: 'White won',
    black_win: 'Black won',
    draw: 'Draw',
    abandoned: 'Abandoned',
  };
  return labels[status] || status || 'Unknown';
}

export function toast(message, type = 'info', timeout = 4200) {
  let stack = document.querySelector('.toast-stack');
  if (!stack) {
    stack = document.createElement('div');
    stack.className = 'toast-stack';
    document.body.appendChild(stack);
  }
  const node = document.createElement('div');
  node.className = `toast toast-${type}`;
  node.innerHTML = `<span class="toast-dot"></span><span>${escapeHtml(message)}</span>`;
  stack.appendChild(node);
  requestAnimationFrame(() => node.classList.add('show'));
  setTimeout(() => {
    node.classList.remove('show');
    setTimeout(() => node.remove(), 300);
  }, timeout);
}

export const PIECE_GLYPHS = {
  P: '♟', N: '♞', B: '♝', R: '♜', Q: '♛', K: '♚',
};
