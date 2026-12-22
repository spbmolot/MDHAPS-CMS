import manifest from '../theme.json';

import { isLocale, type Locale } from './i18n';

const detail = /^\/(?:services|specialists)\/[^/]+\/?$/;

export function routeLocale(path: string, lang: string | null) {
  const code = detail.test(path) ? lang : path.split('/')[1];
  return isLocale(code) ? code : undefined;
}

// CMS pages use a locale prefix. Detail routes keep their permanent path.
// Preserve anchors, preview tokens and any other query parameters.
export function localizedHref(href: string, locale?: Locale) {
  if (!locale) return href;
  const url = new URL(href, 'https://studio.invalid');
  const path = url.pathname;
  if (detail.test(path)) {
    url.searchParams.set('lang', locale);
  } else {
    const parts = path.split('/').filter(Boolean);
    if (isLocale(parts[0])) parts.shift();
    if (parts.length === 2 && parts[0] === 'forms' && /^[a-z0-9-]+$/.test(parts[1])) {
      return '/' + locale + '/forms/' + parts[1] + url.search + url.hash;
    }
    if (
      parts.length > 1 ||
      (parts[0] && (!/^[a-z0-9-]+$/.test(parts[0]) || manifest.reservedSlugs.includes(parts[0])))
    )
      return href;
    url.pathname = '/' + locale + '/' + (parts[0] || 'home');
  }
  return url.pathname + url.search + url.hash;
}

export function direction(locale: Locale) {
  return locale === 'ar' ? 'rtl' : 'ltr';
}
