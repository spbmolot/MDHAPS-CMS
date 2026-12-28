'use client';

import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { createElement, useEffect, useRef, useState, useSyncExternalStore } from 'react';

import {
  accentStore,
  setProfileLocale,
  setProfileTheme,
} from '../../../packages/appearance/profile';
import { connectSiteAccent } from '../../../packages/appearance/site';

import { LanguageMenu } from './LanguageMenu';
import { isLocale, messages, type Locale } from './i18n';
import { localizedHref } from './routes';

const previousLocale = 'studio.before-profile-locale';
const guestLocale = 'studio.guest-locale';

function destination(locale: Locale) {
  const { pathname, search, hash } = window.location;
  return localizedHref(pathname + search + hash, locale);
}

export function AccentPicker({ language, active }: { language: Locale; active: Locale[] }) {
  useEffect(connectSiteAccent, []);
  const { theme, locale, status, preferenceError } = useSyncExternalStore(
    accentStore.subscribe,
    accentStore.getSnapshot,
    accentStore.getServerSnapshot
  );
  const path = usePathname();
  const router = useRouter();
  const preview = useSearchParams().has('preview_token');
  const labels = messages[language];
  const [guestDark, setGuestDark] = useState(false);
  const dark = theme === null ? guestDark : theme === 'dark';
  const manual = useRef<Locale | null>(null);
  const busy = status === 'loading';

  useEffect(() => {
    try {
      const local = localStorage.getItem('theme');
      setGuestDark(local ? local === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches);
    } catch {
      /* Local storage is optional. */
    }
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  useEffect(() => {
    if (status !== 'saved' && status !== 'guest') return;
    const choice = isLocale(locale) && active.includes(locale) ? locale : null;
    const explicit = choice !== null && manual.current === choice;
    manual.current = null;
    if (!explicit && (preview || document.getElementById('studio-not-found'))) return;

    // Save the tab's language before applying account preferences. Never
    // copy an account choice to the next anonymous visitor's defaults.
    let target = choice;
    try {
      const before = sessionStorage.getItem(previousLocale);
      const stored = path === '/' ? localStorage.getItem(guestLocale) : null;
      if (choice && !before) {
        sessionStorage.setItem(previousLocale, isLocale(stored) ? stored : language);
      }
      if (!choice && isLocale(before)) {
        target = before;
        sessionStorage.removeItem(previousLocale);
      }
      if (!target && isLocale(stored)) target = stored;
    } catch {
      /* URL navigation also works without storage. */
    }
    if (target && active.includes(target) && target !== language)
      router.replace(destination(target), { scroll: false });
  }, [active, language, locale, status, path, preview, router]);

  function switchTheme() {
    const next = dark ? 'light' : 'dark';
    if (setProfileTheme(next)) return;
    setGuestDark(!dark);
    try {
      localStorage.setItem('theme', next);
    } catch {
      /* In-memory only. */
    }
  }
  function switchLanguage(next: Locale) {
    manual.current = next;
    if (setProfileLocale(next)) return;
    manual.current = null;
    try {
      localStorage.setItem(guestLocale, next);
    } catch {
      /* The current URL still records the guest's choice. */
    }
    if (next !== language) router.push(destination(next), { scroll: false });
  }

  return (
    <div className="display-tools">
      <LanguageMenu
        active={active}
        key={language}
        value={language}
        onSelect={switchLanguage}
        disabled={busy}
      />
      {createElement('mdhaps-accent', {
        lang: language,
        style: { display: 'inline-block', width: 40, height: 40, flexShrink: 0 },
      })}
      <button
        type="button"
        onClick={switchTheme}
        disabled={busy}
        aria-label={dark ? labels.light : labels.dark}
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          width="19"
          height="19"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          {dark ? (
            <>
              <circle cx="12" cy="12" r="4" />
              <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" />
            </>
          ) : (
            <path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z" />
          )}
        </svg>
      </button>
      {preferenceError && (
        <span role="alert">
          {labels.notSaved}{' '}
          <button type="button" onClick={accentStore.retry}>
            {labels.retry}
          </button>
        </span>
      )}
    </div>
  );
}
