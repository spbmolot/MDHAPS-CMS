/**
 * Shared helpers for working with posts: tag parsing, date formatting,
 * and reading time.
 */

// The default post type stores tags as "a, b"; older content may hold an array
export function parseTags(value: unknown): string[] {
  const items = Array.isArray(value) ? value : typeof value === 'string' ? value.split(',') : [];
  return Array.from(new Set(items.map((tag) => String(tag).trim()).filter(Boolean)));
}

// Dates are formatted in the visitor's locale. Intl.DateTimeFormat instances
// are expensive to build, so they are cached per locale + shape; the locale
// codes are valid BCP-47 tags and can be passed through as they are.
const formatters = new Map<string, Intl.DateTimeFormat>();

function dateFormat(locale: string, month: 'long' | 'short'): Intl.DateTimeFormat {
  const key = `${locale}:${month}`;
  let formatter = formatters.get(key);
  if (!formatter) {
    formatter = new Intl.DateTimeFormat(locale, {
      year: 'numeric',
      month,
      day: 'numeric',
    });
    formatters.set(key, formatter);
  }
  return formatter;
}

export function formatDateLong(iso: string, locale: string = 'en-US'): string {
  return dateFormat(locale, 'long').format(new Date(iso));
}

export function formatDateShort(iso: string, locale: string = 'en-US'): string {
  return dateFormat(locale, 'short').format(new Date(iso));
}

/**
 * Rough reading time at ~200 words per minute, computed over the body text
 * with HTML stripped. Never less than a minute.
 */
export function readingTimeMinutes(html: string): number {
  const text = html.replace(/<[^>]*>/g, ' ');
  const words = text.split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.round(words / 200));
}
