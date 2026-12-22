'use client';

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { setProfileTheme, useAccentProfile } from './accent-profile';

type Theme = 'light' | 'dark';
type ThemeState = { theme: Theme | null; setTheme: (theme: Theme) => void };
const ThemeContext = createContext<ThemeState | null>(null);

function guestPreference(): Theme {
  try {
    const stored = localStorage.getItem('theme');
    if (stored === 'dark' || stored === 'light') return stored;
  } catch {
    // Storage is optional in a private session.
  }
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [guestTheme, setGuestTheme] = useState<Theme | null>(null);
  const { theme: preferredTheme } = useAccentProfile();
  const theme = preferredTheme ?? guestTheme;

  useEffect(() => {
    setGuestTheme(guestPreference());
    const syncGuest = (event: StorageEvent) => {
      if (event.key === 'theme' || event.key === null) setGuestTheme(guestPreference());
    };
    window.addEventListener('storage', syncGuest);
    return () => window.removeEventListener('storage', syncGuest);
  }, []);

  useLayoutEffect(() => {
    if (theme) document.documentElement.classList.toggle('dark', theme === 'dark');
  }, [theme]);

  const setTheme = useCallback((next: Theme) => {
    if (setProfileTheme(next)) return;
    setGuestTheme(next);
    try {
      localStorage.setItem('theme', next);
    } catch {
      // The guest's choice still applies to this tab.
    }
  }, []);

  const value = useMemo(() => ({ theme, setTheme }), [theme, setTheme]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  const state = useContext(ThemeContext);
  if (!state) throw new Error('Expected a ThemeProvider');
  return state;
}
