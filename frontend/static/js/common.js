const API_BASE = '/api';

const state = {
  token: localStorage.getItem('bazehub_token') || '',
  user: null,
};

const readyCallbacks = [];
let isReady = false;

const authStatusEl = document.getElementById('authStatus');
const toastEl = document.getElementById('toast');

function showToast(message, isError = false) {
  if (!toastEl) return;
  toastEl.textContent = message;
  toastEl.style.background = isError ? '#7f1d1d' : '#111827';
  toastEl.classList.add('show');
  setTimeout(() => toastEl.classList.remove('show'), 2500);
}

function setToken(token) {
  state.token = token || '';
  if (state.token) {
    localStorage.setItem('bazehub_token', state.token);
  } else {
    localStorage.removeItem('bazehub_token');
  }
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const hasFormDataBody = options.body instanceof FormData;
  if (!hasFormDataBody && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  if (state.token) {
    headers.Authorization = `Bearer ${state.token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || 'Request failed');
  }

  return payload;
}

function renderAuthStatus() {
  if (!authStatusEl) return;
  if (!state.user) {
    authStatusEl.textContent = 'Not signed in';
    return;
  }

  const adminTag = state.user.is_admin ? ' • Admin' : '';
  authStatusEl.textContent = `${state.user.full_name}${adminTag}`;
}

async function loadMe() {
  if (!state.token) {
    state.user = null;
    renderAuthStatus();
    return null;
  }

  try {
    const result = await api('/auth/me');
    state.user = result.user;
    renderAuthStatus();
    return state.user;
  } catch {
    state.user = null;
    setToken('');
    renderAuthStatus();
    return null;
  }
}

function onReady(callback) {
  if (isReady) {
    callback();
    return;
  }
  readyCallbacks.push(callback);
}

function formatMoney(value) {
  return new Intl.NumberFormat('en-NG', {
    style: 'currency',
    currency: 'NGN',
    maximumFractionDigits: 0,
  }).format(value);
}

window.BazeHub = {
  state,
  api,
  onReady,
  showToast,
  setToken,
  loadMe,
  formatMoney,
};

async function bootstrap() {
  await loadMe();
  isReady = true;
  readyCallbacks.forEach((cb) => cb());
}

document.addEventListener('DOMContentLoaded', bootstrap);
