'use client';

import { analyticsQuery, analyticsView } from './analytics-view';

// Keep only known editorial destinations and the parameters each page needs.
// Never accept a redirect URL from a query string.
const editorialViews = new Map<string, string[]>([
  ['translations', ['content_id', 'q', 'content_type', 'locale', 'state', 'page']],
  ['audit', []],
  ['dependencies', ['id']],
  ['calendar', []],
  ['media', []],
  ['transfer', []],
  ['sandbox', []],
  ['content/edit', ['type', 'slug']],
]);

export function editorialView(name: string | null, query: URLSearchParams) {
  const keys = name && editorialViews.get(name);
  if (!keys) return null;
  const params = new URLSearchParams();
  for (const key of keys) {
    const value = query.get(key);
    if (value) params.set(key, value);
  }
  if (name === 'content/edit' && !params.has('slug')) return null;
  return { name, params };
}

// '' or '/' (set at build time behind a reverse proxy) means same origin: /api/...
// ('/' exists for Windows, where an empty environment variable is unset)
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8020').replace(
  /\/+$/,
  ''
);

// basePath the admin was built with (ADMIN_BASE_PATH), for URLs Next does not prefix itself
export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? '';

if (typeof window !== 'undefined') {
  // Discard credentials left behind by older builds, including on the login page.
  try {
    localStorage.removeItem('auth_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
  } catch {
    // Storage can be disabled. Authentication does not depend on it.
  }
}

const SESSION = '/api/auth/session';
const ME = '/api/auth/me';

function send(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  headers.set('X-MDHAPS-Session', '1');
  return fetch(`${API_URL}${path}`, {
    ...init,
    headers,
    credentials: 'include',
    cache: 'no-store',
  });
}

// The server rotates the handle on every refresh. Serialize across tabs as well
// as within this document, and never undo a concurrent sign-out.
async function withSessionLock(action: () => Promise<Response>): Promise<Response> {
  if (!navigator.locks) return action();
  return await navigator.locks.request('mdhaps-session', action);
}

let refreshing: Promise<Response> | null = null;

async function refreshSession() {
  // A different tab may already have refreshed while we waited for the lock.
  const current = await send(ME);
  if (current.status !== 401) return current;
  const renewed = await send(`${SESSION}/refresh`, { method: 'POST' });
  if (renewed.status !== 401) return renewed;
  // Also support browsers without Web Locks.
  return send(ME);
}

/** Retry once on session expiry. A temporary outage must never discard a draft. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const dispatch = () => send(path, init);
  const sessionAction = path.startsWith(`${SESSION}/`);
  const response = await (sessionAction ? withSessionLock(dispatch) : dispatch());
  if (response.status !== 401 || (sessionAction && path !== `${SESSION}/change-password`)) {
    return response;
  }
  refreshing ??= withSessionLock(refreshSession).finally(() => {
    refreshing = null;
  });
  const refreshed = await refreshing;
  if (refreshed.ok) return sessionAction ? withSessionLock(dispatch) : dispatch();
  if (refreshed.status === 401) {
    // Preserve supported deep links without accepting a redirect URL.
    const here = new URL(window.location.href);
    const login = new URL(`${BASE_PATH}/login`, here.origin);
    const tool = editorialView(here.pathname.slice(BASE_PATH.length + 1), here.searchParams);
    if (tool) {
      login.searchParams.set('view', tool.name);
      tool.params.forEach((value, key) => login.searchParams.set(key, value));
    } else if (here.pathname === `${BASE_PATH}/analytics`) {
      login.search = analyticsQuery(analyticsView(here.searchParams));
      login.searchParams.set('view', 'analytics');
    } else if (here.pathname === `${BASE_PATH}/sites`) {
      const id = here.searchParams.get('site');
      if (id) login.searchParams.set('site', id);
    } else if (here.pathname === `${BASE_PATH}/forms`) {
      login.searchParams.set('view', 'forms');
      if (here.searchParams.get('tab') === 'leads') login.searchParams.set('tab', 'leads');
      const id = here.searchParams.get('lead');
      if (id) login.searchParams.set('lead', id);
    }
    window.location.replace(login.href);
    return response;
  }
  return refreshed.clone();
}
