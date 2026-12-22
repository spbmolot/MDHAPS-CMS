'use client';

/**
 * Admin UI internationalization.
 *
 * The signed-in profile takes precedence over the browser's guest locale.
 * Switching only re-renders subscribers and updates html lang/dir (including
 * Arabic RTL). The admin URL and mounted forms stay intact.
 *
 * First-time visitors (who never picked a language) get one geo-detection
 * attempt per session against GET /api/geo/locale; a supported non-English
 * result is applied as a soft, non-explicit choice. See EXPLICIT_KEY/AUTO_KEY
 * below for the manual-vs-auto model.
 */
import {
  Fragment,
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useState,
} from 'react';
import type { ReactNode } from 'react';

import { setProfileLocale, useAccentProfile } from '@/lib/accent-profile';
import { apiFetch } from '@/lib/api';
import { en } from './en';
import type { Dictionary } from './en';
import { ru } from './ru';
import { zh } from './zh';
import { es } from './es';
import { fr } from './fr';
import { de } from './de';
import { pt } from './pt';
import { ja } from './ja';
import { ar } from './ar';
import { hi } from './hi';

export const LOCALE_CODES = ['en', 'ru', 'zh', 'es', 'fr', 'de', 'pt', 'ja', 'ar', 'hi'] as const;

export type LocaleCode = (typeof LOCALE_CODES)[number];

/**
 * Display order for every language picker (header switcher, login page,
 * settings): Russian first, then English, then the rest. LOCALE_CODES above
 * stays in the canonical (English-first) order and is used for validation.
 */
export const LOCALE_ORDER: readonly LocaleCode[] = [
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

export function isSupportedLocale(value: string): value is LocaleCode {
  return (LOCALE_CODES as readonly string[]).includes(value);
}

/** Native names — shown in the language switcher, never translated. */
export const LOCALE_NAMES: Record<LocaleCode, string> = {
  en: 'English',
  ru: 'Русский',
  zh: '中文',
  es: 'Español',
  fr: 'Français',
  de: 'Deutsch',
  pt: 'Português',
  ja: '日本語',
  ar: 'العربية',
  hi: 'हिन्दी',
};

const RTL_LOCALES: readonly LocaleCode[] = ['ar'];

const dictionaries: Record<LocaleCode, Dictionary> = { en, ru, zh, es, fr, de, pt, ja, ar, hi };

export const STORAGE_KEY = 'locale';

/**
 * Provenance markers next to `locale` in localStorage:
 * - `locale_explicit` = '1' — the user picked the language themselves (header
 *   switcher or settings). This is the hard choice: geo-detection never runs
 *   and never overrides it.
 * - `locale_auto` = '1' — the stored `locale` came from geo-detection, not
 *   from the user. Needed to tell apart pre-feature manual choices (bare
 *   `locale` with no markers) from auto-detected ones: only the former are
 *   migrated to explicit, because before geo-detection existed the switcher
 *   was the only writer of `locale`.
 */
export const EXPLICIT_KEY = 'locale_explicit';
export const AUTO_KEY = 'locale_auto';

/** sessionStorage flag: geo-detection runs at most once per browser session */
const DETECTED_KEY = 'locale_detected';

export function isRtl(locale: LocaleCode): boolean {
  return RTL_LOCALES.includes(locale);
}

/* ------------------------------ key typing ------------------------------ */

/** Dot-joined leaf keys of the dictionary: 'nav.dashboard', 'common.save', … */
type KeyOf<T> = {
  [K in keyof T & string]: T[K] extends string ? K : `${K}.${KeyOf<T[K]>}`;
}[keyof T & string];

export type I18nKey = KeyOf<Dictionary>;

export type TFunction = (key: I18nKey, vars?: Record<string, string | number>) => string;

/* ------------------------------ resolution ------------------------------ */

function lookup(dict: Dictionary, key: string): string | undefined {
  let node: unknown = dict;
  for (const part of key.split('.')) {
    if (node === null || typeof node !== 'object') return undefined;
    node = (node as Record<string, unknown>)[part];
  }
  return typeof node === 'string' ? node : undefined;
}

export function interpolate(text: string, vars: Record<string, string | number>): string {
  return text.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in vars ? String(vars[name]) : match
  );
}

function makeT(locale: LocaleCode): TFunction {
  const dict = dictionaries[locale];
  return (key, vars) => {
    // English is complete by construction, so it is the fallback chain end;
    // the raw key is the last resort and makes gaps visible in development.
    const raw = lookup(dict, key) ?? lookup(en, key) ?? key;
    return vars ? interpolate(raw, vars) : raw;
  };
}

/**
 * Like t(), but the placeholders are replaced with React nodes instead of
 * strings — for messages that embed <code> or other markup. Placeholders
 * missing from the template drop their node silently.
 */
export function richText(template: string, vars: Record<string, ReactNode>): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /\{(\w+)\}/g;
  let last = 0;
  let match: RegExpExecArray | null;
  while ((match = re.exec(template)) !== null) {
    if (match.index > last) out.push(template.slice(last, match.index));
    const node = vars[match[1]];
    out.push(<Fragment key={`v${match.index}`}>{node ?? match[0]}</Fragment>);
    last = match.index + match[0].length;
  }
  if (last < template.length) out.push(template.slice(last));
  return out;
}

/* -------------------------------- context ------------------------------- */

interface I18nContextValue {
  locale: LocaleCode;
  setLocale: (locale: LocaleCode) => void;
  t: TFunction;
  /** false during SSR and the first client render — both are always English */
  mounted: boolean;
}

const I18nContext = createContext<I18nContextValue | null>(null);

function readStoredLocale(): LocaleCode | null {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored && (LOCALE_CODES as readonly string[]).includes(stored)) {
      return stored as LocaleCode;
    }
  } catch {
    // private mode: fall through to the default
  }
  return null;
}

export function I18nProvider({ children }: { children: ReactNode }) {
  // Always 'en' initially so the first client render matches the server HTML
  const [guestLocale, setGuestLocale] = useState<LocaleCode>('en');
  const { locale: preference } = useAccentProfile();
  const preferredLocale = preference && isSupportedLocale(preference) ? preference : null;
  const locale = preferredLocale ?? guestLocale;
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    const stored = readStoredLocale();
    if (stored) setGuestLocale(stored);
    setMounted(true);
    const syncGuest = (event: StorageEvent) => {
      if (event.key === STORAGE_KEY || event.key === null)
        setGuestLocale(readStoredLocale() ?? 'en');
    };
    window.addEventListener('storage', syncGuest);
    return () => window.removeEventListener('storage', syncGuest);
  }, []);

  useLayoutEffect(() => {
    if (!mounted) return;
    document.documentElement.lang = locale;
    document.documentElement.dir = isRtl(locale) ? 'rtl' : 'ltr';
  }, [locale, mounted]);

  // Geo-detection of the interface language on the first visit. Runs at most
  // once per browser session, never blocks rendering and never overrides a
  // manual choice. Fail-open: any error, timeout, unsupported or English
  // result leaves the interface in English, with no retries.
  useEffect(() => {
    if (preferredLocale) return;
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      const explicit = localStorage.getItem(EXPLICIT_KEY);
      const auto = localStorage.getItem(AUTO_KEY);
      if (stored && isSupportedLocale(stored) && !explicit && !auto) {
        // Migration: before geo-detection existed the switcher was the only
        // writer of `locale`, so a bare stored value is a manual choice.
        localStorage.setItem(EXPLICIT_KEY, '1');
      }
      if (localStorage.getItem(EXPLICIT_KEY)) return;
      if (sessionStorage.getItem(DETECTED_KEY)) return;
    } catch {
      return; // private mode without working storage: stay English
    }

    let cancelled = false;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 4000);

    // The session flag is written only when the attempt CONCLUDES. React
    // StrictMode in dev mounts effects twice and the first copy is aborted by
    // its own cleanup — that aborted copy must not consume the one attempt.
    const markDetected = () => {
      try {
        sessionStorage.setItem(DETECTED_KEY, '1');
      } catch {
        // private mode: detection simply may run once more next session
      }
    };

    void (async () => {
      try {
        const res = await apiFetch('/api/geo/locale', { signal: controller.signal });
        const data: unknown = res.ok ? await res.json().catch(() => null) : null;
        if (cancelled) return;
        // A finished attempt — whatever it returned — is the one per session
        markDetected();
        const raw =
          data &&
          typeof data === 'object' &&
          typeof (data as { locale?: unknown }).locale === 'string'
            ? (data as { locale: string }).locale
            : null;
        // Tolerate regional/upper-case variants ('pt-BR' → 'pt') — the
        // contract promises bare codes, but accept-language parsing is fuzzy
        const detected = raw ? raw.toLowerCase().split('-')[0] : null;
        // English means "nothing better to suggest": keep the default
        if (!detected || !isSupportedLocale(detected) || detected === 'en') return;
        try {
          // The user may have picked a language while the request was in
          // flight — a manual choice always wins
          if (localStorage.getItem(EXPLICIT_KEY)) return;
          if (localStorage.getItem(STORAGE_KEY) === detected) return;
          // Auto-detected locale is stored WITHOUT the explicit flag, so a
          // later detection may refresh it; `locale_auto` marks its origin
          localStorage.setItem(STORAGE_KEY, detected);
          localStorage.setItem(AUTO_KEY, '1');
        } catch {
          // private mode: apply for this session only, nothing persists
        }
        if (!cancelled) setGuestLocale(detected);
      } catch {
        // fail-open: network error, timeout or a missing endpoint stays
        // English; the failed attempt still counts as the one per session
        if (!cancelled) markDetected();
      } finally {
        clearTimeout(timer);
      }
    })();

    return () => {
      cancelled = true;
      controller.abort();
      clearTimeout(timer);
    };
  }, [preferredLocale]);

  const setLocale = useCallback((next: LocaleCode) => {
    if (setProfileLocale(next)) return;
    setGuestLocale(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
      // Every call comes from a manual choice (switcher or settings), so it
      // is the hard choice: marked explicit, auto origin cleared
      localStorage.setItem(EXPLICIT_KEY, '1');
      localStorage.removeItem(AUTO_KEY);
    } catch {
      // private mode: the choice simply resets on reload
    }
  }, []);

  const t = useMemo(() => makeT(locale), [locale]);

  const value = useMemo(() => ({ locale, setLocale, t, mounted }), [locale, setLocale, t, mounted]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error('useI18n must be used within I18nProvider');
  return ctx;
}

export function useT(): TFunction {
  return useI18n().t;
}
