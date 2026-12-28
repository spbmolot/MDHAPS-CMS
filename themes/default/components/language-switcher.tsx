'use client';

import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { Check } from 'lucide-react';
import { accentStore, setProfileLocale } from '../../../packages/appearance/profile';
import { useRouting } from '@/lib/i18n/client-routing';
import {
  navigation,
  type PublicLanguages,
  isValidLocale,
  localeChoiceCookie,
  localeNavigationCookie,
  localeNativeNames,
  type Locale,
} from '@/lib/i18n/config';

const guestLocaleKey = 'mdhaps.before-profile-locale';

// Switching [locale] may remount the root layout. Remember the guest's
// original language per tab without writing account choices to guest cookies.
function guestLocale(current: Locale, usingProfile: boolean): Locale | null {
  try {
    const stored = sessionStorage.getItem(guestLocaleKey);
    if (stored && isValidLocale(stored)) {
      if (!usingProfile) sessionStorage.removeItem(guestLocaleKey);
      return stored;
    }
    if (usingProfile) {
      const explicit = document.cookie
        .split('; ')
        .find((cookie) => cookie.startsWith(localeChoiceCookie + '='))
        ?.split('=')[1];
      sessionStorage.setItem(
        guestLocaleKey,
        explicit && isValidLocale(explicit) ? explicit : current
      );
    }
  } catch {
    // Blocked storage must not prevent selecting a language.
  }
  return null;
}

function destination(target: Locale, languages: PublicLanguages): string {
  const { localizedHref, stripLocalePrefix } = navigation(languages);
  const { pathname, search, hash } = window.location;
  const { path } = stripLocalePrefix(pathname);
  return localizedHref(target, path) + search + hash;
}

interface LanguageSwitcherProps {
  locale: Locale;
  /** aria-label of the toggle button, from the dictionary */
  label: string;
}

/**
 * Language dropdown next to the theme toggle. Switches the URL, keeping the
 * current page: the locale prefix is stripped off the path and the target
 * locale's prefix is applied instead (the default one gets none).
 *
 * The query and hash are read from window.location at navigation time rather than
 * through useSearchParams: that hook would opt every statically rendered
 * page into client-side rendering just because the header sits in the
 * layout, while a click handler reads the freshest ?page=&tag=&q= anyway.
 */
export function LanguageSwitcher({ locale, label }: LanguageSwitcherProps) {
  const { active, primary } = useRouting();
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const router = useRouter();
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const manual = useRef<Locale | null>(null);
  const { locale: preferred, status } = useSyncExternalStore(
    accentStore.subscribe,
    accentStore.getSnapshot,
    accentStore.getServerSnapshot
  );

  // Let the PATCH finish before replacing the locale segment. A new layout
  // could otherwise load the old value and navigate straight back.
  useEffect(() => {
    if (status !== 'saved' && status !== 'guest') return;
    const choice =
      preferred && isValidLocale(preferred) && active.includes(preferred) ? preferred : null;
    const explicit = choice !== null && manual.current === choice;
    manual.current = null;
    // A preview URL points at the specific translation the editor requested.
    if (!explicit && new URLSearchParams(window.location.search).has('preview_token')) return;

    const navigate = () => {
      const previous = guestLocale(locale, Boolean(choice));
      const target = choice ?? previous;
      if (!target || !active.includes(target) || target === locale) return;
      if (target === primary) {
        // Suppress geo for a possible full-page navigation only. Do not
        // replace the guest's year-long language preference.
        document.cookie = `${localeNavigationCookie}=1; max-age=30; path=/; samesite=lax`;
      }
      router.replace(destination(target, { active, primary }), { scroll: false });
    };
    const draft = document.querySelector('[data-comment-draft]');
    if (draft && !explicit) {
      // Changing languages in another tab must not discard a comment in progress.
      const observer = new MutationObserver(() => {
        if (draft.hasAttribute('data-comment-draft')) return;
        observer.disconnect();
        navigate();
      });
      observer.observe(draft, { attributes: true, attributeFilter: ['data-comment-draft'] });
      return () => observer.disconnect();
    }
    navigate();
    return undefined;
  }, [active, primary, locale, pathname, preferred, router, status]);

  // Close after a navigation, on Escape, and on outside clicks
  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    const onPointerDown = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('mousedown', onPointerDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('mousedown', onPointerDown);
    };
  }, [open]);

  const switchTo = (target: Locale) => {
    setOpen(false);
    manual.current = target;
    if (setProfileLocale(target)) return;
    manual.current = null;
    guestLocale(locale, false);
    document.cookie = `${localeChoiceCookie}=${target}; max-age=31536000; path=/; samesite=lax`;
    if (target !== locale) router.push(destination(target, { active, primary }));
  };

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        disabled={status === 'loading'}
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-label={label}
        onClick={() => setOpen((value) => !value)}
        className="header-tool !w-10 !rounded-[11px] border border-border bg-surface text-sm font-bold uppercase tracking-wide"
      >
        {locale}
      </button>

      {open && (
        <div
          role="listbox"
          aria-label={label}
          className="absolute end-0 top-full z-50 mt-2 max-h-[70dvh] w-44 overflow-y-auto rounded-xl border border-border bg-surface py-1 shadow-pop"
        >
          {active.map((item) => {
            const active = item === locale;
            return (
              <button
                key={item}
                type="button"
                role="option"
                aria-selected={active}
                onClick={() => switchTo(item)}
                className={`flex w-full items-center gap-2 px-3 py-2 text-start text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring ${
                  active
                    ? 'bg-surface-muted font-medium text-foreground'
                    : 'text-muted hover:bg-surface-muted hover:text-foreground'
                }`}
              >
                <span className="flex-1">{localeNativeNames[item]}</span>
                {active && <Check className="h-4 w-4 text-primary" aria-hidden="true" />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
