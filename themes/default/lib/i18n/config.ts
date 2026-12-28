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

/** Prevent a geo redirect while switching to an unprefixed URL. */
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

export interface PublicLanguages {
  primary: Locale;
  active: Locale[];
}

// Theme dictionaries and content languages have independent lifecycles.
// An installation can also support languages from a different custom theme.
export function publicLanguages(rows: unknown, fallback: Locale): PublicLanguages {
  const valid = Array.isArray(rows)
    ? rows.filter((row) => row?.is_active === true && isValidLocale(row.code))
    : [];
  const active = localeMenuOrder.filter((code) => valid.some((row) => row.code === code));
  const primary =
    valid.find((row) => row.is_default === true)?.code ??
    (active.includes(fallback) ? fallback : active[0]) ??
    fallback;
  return { primary, active: active.length ? active : [primary] };
}

export function navigation({ primary }: PublicLanguages) {
  function localizedHref(locale: Locale, path: string) {
    const clean = path.startsWith('/') ? path : '/' + path;
    return locale === primary ? clean : '/' + locale + (clean === '/' ? '' : clean);
  }

  function stripLocalePrefix(pathname: string): { locale: Locale; path: string } {
    const segments = pathname.split('/');
    const first = segments[1] || '';
    if (isValidLocale(first)) {
      const rest = segments.slice(2).join('/');
      return { locale: first, path: rest ? '/' + rest : '/' };
    }
    return { locale: primary, path: pathname || '/' };
  }
  return { localizedHref, stripLocalePrefix };
}

// Site-wide dictionary pages have no associated content record. CMS items
// advertise only their source and live translations. A fallback page points
// to the source and never claims its URL as a language version.
export function alternates(
  { primary, active }: PublicLanguages,
  current: Locale,
  href: (locale: Locale) => string,
  published: readonly string[] = active
) {
  const available = active.filter((code) => code === primary || published.includes(code));
  const original = href(primary);
  if (!available.includes(current)) return { canonical: original };
  const languages: Record<string, string> = {};
  for (const code of available) languages[code] = href(code);
  languages['x-default'] = original;
  return { canonical: href(current), languages };
}
