/**
 * Locale configuration for the public site.
 *
 * URL scheme is "prefix as-needed": the default locale (en) is served from
 * clean paths (/blog/x), every other locale gets a prefix (/ru/blog/x).
 * Unprefixed requests are rewritten — not redirected — to /en/... by the
 * middleware, so the address bar stays clean for the default language.
 */

export const locales = ['en', 'ru', 'zh', 'es', 'fr', 'de', 'pt', 'ja', 'ar', 'hi'] as const;

export type Locale = (typeof locales)[number];

export const defaultLocale: Locale = 'en';

/**
 * Display order of the language switcher menu: Russian first, then
 * English, then the rest by approximate speaker population. This is only
 * the menu order — `locales` itself stays a neutral list keyed off the
 * default locale, and nothing else may depend on this sequence.
 */
export const localeMenuOrder: readonly Locale[] = [
  'ru',
  'en',
  'zh',
  'es',
  'fr',
  'de',
  'pt',
  'ja',
  'ar',
  'hi',
];

/** Cookie recording an explicit language choice. While present, the
 * middleware never auto-detects the locale — the choice is final. */
export const localeChoiceCookie = 'locale_choice';

/** Prevent a geo redirect while switching to an unprefixed English URL. */
export const localeNavigationCookie = 'mdhaps-locale-navigation';

/** Native names, shown in the language switcher (never translated) */
export const localeNativeNames: Record<Locale, string> = {
  en: 'English',
  ru: 'Русский',
  zh: '简体中文',
  es: 'Español',
  fr: 'Français',
  de: 'Deutsch',
  pt: 'Português',
  ja: '日本語',
  ar: 'العربية',
  hi: 'हिन्दी',
};

/** og:locale values for Open Graph */
export const localeOg: Record<Locale, string> = {
  en: 'en_US',
  ru: 'ru_RU',
  zh: 'zh_CN',
  es: 'es_ES',
  fr: 'fr_FR',
  de: 'de_DE',
  pt: 'pt_PT',
  ja: 'ja_JP',
  ar: 'ar_AR',
  hi: 'hi_IN',
};

const rtlLocales: ReadonlySet<string> = new Set(['ar']);

export function isRtl(locale: Locale): boolean {
  return rtlLocales.has(locale);
}

export function isValidLocale(value: string): value is Locale {
  return (locales as readonly string[]).includes(value);
}

/**
 * Prefix a site path with the locale unless it is the default one.
 * `path` is a clean site path starting with '/', without any locale prefix.
 */
export function localizedHref(locale: Locale, path: string): string {
  const clean = path.startsWith('/') ? path : `/${path}`;
  if (locale === defaultLocale) return clean;
  return `/${locale}${clean === '/' ? '' : clean}`;
}

/**
 * Split a browser pathname into the locale it carries and the clean path.
 * The default locale never has a prefix, so a missing prefix means 'en'.
 */
export function stripLocalePrefix(pathname: string): { locale: Locale; path: string } {
  const segments = pathname.split('/');
  const first = segments[1] || '';
  if (isValidLocale(first)) {
    const rest = segments.slice(2).join('/');
    return { locale: first, path: rest ? `/${rest}` : '/' };
  }
  return { locale: defaultLocale, path: pathname || '/' };
}

/**
 * hreflang/prefixed path pairs for a clean site path: every locale maps to
 * its own URL, with x-default pointing at the unprefixed (English) one.
 * Values are relative; Next.js resolves them against metadataBase.
 */
export function localeAlternates(path: string): Record<string, string> {
  const clean = path.startsWith('/') ? path : `/${path}`;
  const languages: Record<string, string> = {};
  for (const locale of locales) {
    languages[locale] = localizedHref(locale, clean);
  }
  languages['x-default'] = clean;
  return languages;
}
