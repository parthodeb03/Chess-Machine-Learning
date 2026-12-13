import { apiFetch, clearSession, getToken } from './api.js';
import { continueAsGuest, signIn, signUp } from './auth.js';

const DASHBOARD = 'index.html';
const errorEl = document.getElementById('auth-error');
const guestBtn = document.getElementById('guest-btn');

if (location.protocol === 'file:') {
  errorEl.textContent = 'Open the app at http://127.0.0.1:8000, not by double-clicking the file.';
}

window.addEventListener('error', (event) => {
  errorEl.textContent = `Page error: ${event.message}`;
});

function goToApp() {
  location.replace(DASHBOARD);
}

function showError(message) {
  errorEl.textContent = message;
}

async function resumeSession() {
  if (!getToken()) return;
  try {
    await apiFetch('/api/auth/profile');
    goToApp();
  } catch {
    clearSession();
  }
}

async function withBusy(button, label, task) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = label;
  showError('');
  try {
    await task();
  } catch (error) {
    showError(error.message || 'Something went wrong. Try again.');
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

document.querySelectorAll('[data-auth-tab]').forEach((button) => {
  button.addEventListener('click', () => {
    document.querySelectorAll('[data-auth-tab]').forEach((tab) => tab.classList.toggle('active', tab === button));
    document.getElementById('login-form').hidden = button.dataset.authTab !== 'login';
    document.getElementById('register-form').hidden = button.dataset.authTab !== 'register';
    document.getElementById('splash-title').textContent = button.dataset.authTab === 'login'
      ? 'Sign in to continue'
      : 'Create your account';
    showError('');
  });
});

document.getElementById('login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  await withBusy(form.querySelector('button[type="submit"]'), 'Signing in…', async () => {
    await signIn({ email: form.email.value, password: form.password.value });
    goToApp();
  });
});

document.getElementById('register-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  await withBusy(form.querySelector('button[type="submit"]'), 'Creating account…', async () => {
    await signUp({
      email: form.email.value,
      username: form.username.value,
      password: form.password.value,
    });
    goToApp();
  });
});

guestBtn.addEventListener('click', async () => {
  await withBusy(guestBtn, 'Starting session…', async () => {
    await continueAsGuest();
    goToApp();
  });
});

await resumeSession();
