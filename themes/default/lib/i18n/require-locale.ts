import { notFound } from 'next/navigation';
import { defaultLocale, isValidLocale, type Locale } from './config';

/**
 * Resolve the route param to a supported locale or end the render with a
 * 404. Pages call this instead of falling back: the middleware rewrites
 * every unprefixed request to /en/…, so a param outside the locale list
 * only appears for paths that slipped past the matcher (e.g. /test.txt —
 * the dot-exclusion lets it hit the [locale] segment directly), and those
 * must be real 404s, not copies of the English home page.
 */
export function requireLocale(value: string): Locale {
  if (!isValidLocale(value)) {
    notFound();
  }
  return value;
}

/**
 * Lenient variant for metadata and layouts: they still need *some* locale
 * when the page itself is about to 404, so they fall back to the default.
 */
export function localeOrDefault(value: string): Locale {
  return isValidLocale(value) ? value : defaultLocale;
}
