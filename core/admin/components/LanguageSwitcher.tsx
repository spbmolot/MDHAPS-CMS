'use client';

import { useEffect, useRef, useState } from 'react';
import { Check } from 'lucide-react';
import { usePreferencesReady } from '@/lib/accent-profile';
import { LOCALE_ORDER, LOCALE_NAMES, useI18n } from '@/lib/i18n';
import type { LocaleCode } from '@/lib/i18n';

/**
 * Interface language picker. I18nProvider applies profile or guest changes
 * instantly. Rendered as a placeholder square
 * until mounted, mirroring ThemeToggle: the server cannot know the stored
 * locale, and the highlighted option would otherwise mismatch hydration.
 */
export default function LanguageSwitcher() {
  const { locale, setLocale, t, mounted } = useI18n();
  const ready = usePreferencesReady();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    if (!ready) {
      setOpen(false);
      return;
    }
    const onPointerDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open, ready]);

  if (!mounted) {
    return <div className="w-10 h-10" aria-hidden="true" />;
  }

  const languageLabel = t('common.language');

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        disabled={!ready}
        onClick={() => setOpen((v) => !v)}
        aria-label={languageLabel}
        aria-expanded={open && ready}
        aria-haspopup="listbox"
        title={languageLabel}
        className="w-10 h-10 inline-flex items-center justify-center rounded-[11px] border border-border bg-surface text-muted enabled:hover:text-foreground enabled:hover:bg-foreground/5 transition-colors focus:outline-none focus:ring-2 focus:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
      >
        <span className="text-sm font-bold uppercase tracking-wide">{locale}</span>
      </button>

      {open && ready && (
        <div
          role="listbox"
          aria-label={languageLabel}
          className="absolute end-0 top-full mt-1 max-h-[70dvh] overflow-y-auto w-44 p-1.5 bg-surface border border-border rounded-xl shadow-pop z-50"
        >
          {LOCALE_ORDER.map((code: LocaleCode) => (
            <button
              key={code}
              type="button"
              role="option"
              aria-selected={locale === code}
              onClick={() => {
                setLocale(code);
                setOpen(false);
              }}
              className={`w-full flex items-center gap-2 px-3 py-2 text-sm text-start rounded-lg transition-colors focus:outline-none focus:bg-foreground/5 ${
                locale === code
                  ? 'text-primary bg-primary/10 font-semibold'
                  : 'text-muted hover:text-foreground hover:bg-foreground/5'
              }`}
            >
              <span className="flex-1">{LOCALE_NAMES[code]}</span>
              {locale === code && <Check className="w-4 h-4 text-primary" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
