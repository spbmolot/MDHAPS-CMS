'use client';

import { useEffect } from 'react';

import type { Locale } from './schema';

// Document-local only. document.referrer does not change during Next.js
// navigation, and Studio intentionally sets a no-referrer policy.
let current: { path: string; locale: Locale; source: string } | undefined;
let first = true;

function allowed() {
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean };
  return (
    nav.doNotTrack !== '1' &&
    !nav.globalPrivacyControl &&
    !location.pathname.includes('/preview/') &&
    !new URLSearchParams(location.search).has('preview_token')
  );
}

function initialReferrer() {
  if (first && document.referrer) {
    try {
      const referrer = new URL(document.referrer);
      if (referrer.origin !== location.origin) return { external: referrer.origin };
      if (!referrer.searchParams.has('preview_token')) return { path: referrer.pathname };
    } catch {
      // No usable referrer.
    }
  }
  return {};
}

export function usePageView(path: string, locale: Locale) {
  useEffect(() => {
    if (!allowed()) {
      first = false;
      current = undefined;
      return;
    }
    // StrictMode may run this effect twice, and the language may change
    // without a change to the path (Studio service and specialist links).
    if (current?.path === path && current.locale === locale) return;
    const referrer = initialReferrer();
    const source = current?.path ?? referrer.path ?? '';
    current = { path, locale, source };
    first = false;
    void fetch('/api/analytics/collect', {
      method: 'POST',
      body: JSON.stringify({ path, locale, title: document.title, referrer: referrer.external }),
      keepalive: true,
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      redirect: 'error',
    }).catch(() => {});
  }, [path, locale]);
}

export function analyticsHeaders(open = false): Record<string, string> {
  if (!allowed()) return {};
  const from = current?.path === location.pathname ? current.source : current?.path;
  const path = from ?? initialReferrer().path ?? '';
  // Keep this optional header ASCII-only. It must never prevent an upload.
  const internal =
    open &&
    path.length <= 512 &&
    /^\/[a-zA-Z0-9_/-]*$/.test(path) &&
    !path.includes('//') &&
    !/\/(admin|api|preview|forms|_next|uploads)(\/|$)/i.test(path);
  return { 'X-MDHAPS-Source': internal ? path : 'direct' };
}

export function recordFocus(endpoint: string, token: string, field: string) {
  if (!token.startsWith('a.') || !allowed()) return;
  void fetch(endpoint + '/field', {
    method: 'POST',
    body: JSON.stringify({ token, field }),
    headers: { 'Content-Type': 'application/json', ...analyticsHeaders() },
    keepalive: true,
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    redirect: 'error',
  }).catch(() => {});
}
