'use client';

import { useEffect, useState } from 'react';
import { apiFetch } from '@/lib/api';

/** Fetch the active theme's contract only for accounts with preview permission. */
export function usePreviewRoute(kind: string, enabled: boolean) {
  const [routes, setRoutes] = useState<Record<string, string>>();
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    apiFetch('/api/themes/preview-routes', { cache: 'no-store', signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (!controller.signal.aborted) setRoutes(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) setRoutes({});
      });
    return () => controller.abort();
  }, [enabled]);
  if (!enabled || !routes || !Object.hasOwn(routes, kind)) return null;
  return typeof routes[kind] === 'string' ? routes[kind] : null;
}

export function previewSiteUrl(): string {
  const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (configuredSiteUrl) return configuredSiteUrl.replace(/\/+$/, '');

  // Same-origin production builds serve the public site on the admin origin;
  // standalone dev keeps using the theme server.
  const apiUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
  if ((apiUrl === '' || apiUrl === '/') && typeof window !== 'undefined') {
    return window.location.origin.replace(/\/+$/, '');
  }
  return 'http://localhost:3010';
}

// A manifest is data. It cannot choose the destination origin or append a
// redirect target. Only complete path segments can be replaced.
const routePattern = /^(?:\/\[locale\])?(?:\/[a-zA-Z0-9_-]+)*\/\[slug\](?:\?lang=\[locale\])?$/;

export function buildPreviewUrl(
  route: string | null,
  slug: string,
  token: string | null,
  locale = ''
): string | null {
  if (
    !route ||
    !routePattern.test(route) ||
    !slug ||
    slug === '.' ||
    slug === '..' ||
    slug.includes('/') ||
    slug.includes('\\') ||
    Array.from(slug).some((c) => c.charCodeAt(0) < 32) ||
    (locale && !/^[a-z]{2}$/.test(locale)) ||
    (token !== null && (typeof token !== 'string' || !token))
  )
    return null;
  const [template, langQuery] = route.split('?');
  const path = template
    .replace('/[locale]', locale ? '/' + locale : '')
    .replace('[slug]', encodeURIComponent(slug));
  if (/^\/(?:[a-z]{2}\/)?(?:api|admin|_next|uploads)(?:\/|$)/i.test(path)) return null;
  try {
    const destination = new URL(previewSiteUrl() + path);
    if (
      !['https:', 'http:'].includes(destination.protocol) ||
      destination.username ||
      destination.password
    )
      return null;
    if (langQuery && locale) destination.searchParams.set('lang', locale);
    if (token) destination.searchParams.set('preview_token', token);
    return destination.href;
  } catch {
    return null;
  }
}
