'use client';

import { Moon, Sun } from 'lucide-react';
import { usePreferencesReady } from '@/lib/accent-profile';
import { useT } from '@/lib/i18n';
import { useTheme } from '@/lib/theme';

export default function ThemeToggle() {
  const t = useT();
  const { theme, setTheme } = useTheme();
  const ready = usePreferencesReady();
  if (!theme) {
    return <div className="w-10 h-10" aria-hidden="true" />;
  }

  const dark = theme === 'dark';
  return (
    <button
      type="button"
      disabled={!ready}
      onClick={() => setTheme(dark ? 'light' : 'dark')}
      aria-label={dark ? t('themeToggle.toLight') : t('themeToggle.toDark')}
      title={dark ? t('themeToggle.light') : t('themeToggle.dark')}
      className="w-10 h-10 inline-flex items-center justify-center rounded-[11px] border border-border bg-surface text-muted enabled:hover:text-foreground enabled:hover:bg-foreground/5 transition-colors focus:outline-none focus:ring-2 focus:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
    >
      {dark ? <Sun className="w-[18px] h-[18px]" /> : <Moon className="w-[18px] h-[18px]" />}
    </button>
  );
}
