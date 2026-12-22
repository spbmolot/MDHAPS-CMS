'use client';

import { useEffect, useState, useSyncExternalStore } from 'react';
import { Moon, Sun } from 'lucide-react';

import { accentStore, setProfileTheme } from '../../../packages/appearance/profile';

type Theme = 'light' | 'dark';

function guestPreference(): Theme {
  try {
    const choice = localStorage.getItem('theme');
    if (choice === 'light' || choice === 'dark') return choice;
  } catch {
    // Private browsing may disable storage.
  }
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

interface ThemeToggleProps {
  labels: {
    toggle: string;
    toLight: string;
    toDark: string;
  };
}

/**
 * Light/dark switch. The initial theme is applied by the blocking inline
 * script in the root layout. Profile changes must leave that local guest
 * preference intact so signing out restores it.
 */
export function ThemeToggle({ labels }: ThemeToggleProps) {
  // null until mounted: the server cannot know the theme, so both server
  // render and the first client render output the same placeholder.
  const [guestTheme, setGuestTheme] = useState<Theme | null>(null);
  const { theme: preferred, status } = useSyncExternalStore(
    accentStore.subscribe,
    accentStore.getSnapshot,
    accentStore.getServerSnapshot
  );
  const theme = preferred ?? guestTheme;

  useEffect(() => {
    const read = () => setGuestTheme(guestPreference());
    const syncGuest = (event: StorageEvent) => {
      if (event.key === 'theme' || event.key === null) read();
    };
    read();
    window.addEventListener('storage', syncGuest);
    return () => window.removeEventListener('storage', syncGuest);
  }, []);

  useEffect(() => {
    if (theme) document.documentElement.classList.toggle('dark', theme === 'dark');
  }, [theme]);

  const toggle = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    if (setProfileTheme(next)) return;
    setGuestTheme(next);
    try {
      localStorage.setItem('theme', next);
    } catch {
      // private mode etc. — the theme still flips for this session
    }
  };

  return (
    <button
      type="button"
      disabled={theme === null || status === 'loading'}
      onClick={toggle}
      aria-label={
        theme === null ? labels.toggle : theme === 'dark' ? labels.toLight : labels.toDark
      }
      className="header-tool !w-10 !rounded-[11px] border border-border bg-surface"
    >
      {theme === null ? (
        // fixed-size placeholder: no layout shift once the real icon appears
        <span className="block h-[18px] w-[18px]" aria-hidden="true" />
      ) : theme === 'dark' ? (
        <Sun className="h-[18px] w-[18px]" aria-hidden="true" />
      ) : (
        <Moon className="h-[18px] w-[18px]" aria-hidden="true" />
      )}
    </button>
  );
}
