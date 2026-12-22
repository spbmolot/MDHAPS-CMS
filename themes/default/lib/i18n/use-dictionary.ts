'use client';

import { useEffect, useState } from 'react';
import type { Dictionary } from './dictionaries/en';
import enFallback from './dictionaries/en';
import type { Locale } from './config';

/**
 * Client-side dictionary loading for components that cannot receive the
 * dictionary from a server parent — the error boundary and the 404 page,
 * which never see `params`. The English dictionary is bundled as the
 * immediate fallback; the matching locale chunk lazy-loads and swaps in.
 * Dynamic import with a template would bundle all locales into one context
 * chunk, so each locale is spelled out explicitly to keep the chunks split.
 */
const loaders: Record<Locale, () => Promise<{ default: Dictionary }>> = {
  en: () => Promise.resolve({ default: enFallback }),
  ru: () => import('./dictionaries/ru'),
  zh: () => import('./dictionaries/zh'),
  es: () => import('./dictionaries/es'),
  fr: () => import('./dictionaries/fr'),
  de: () => import('./dictionaries/de'),
  pt: () => import('./dictionaries/pt'),
  ja: () => import('./dictionaries/ja'),
  ar: () => import('./dictionaries/ar'),
  hi: () => import('./dictionaries/hi'),
};

export function useDictionary(locale: Locale): Dictionary {
  // English first: it is bundled anyway, so the very first render is never empty
  const [dict, setDict] = useState<Dictionary>(enFallback);

  useEffect(() => {
    let active = true;
    if (locale === 'en') {
      setDict(enFallback);
      return;
    }
    loaders[locale]()
      .then((module) => {
        if (active) setDict(module.default);
      })
      .catch(() => {
        // network hiccup on the chunk — the English fallback stays
      });
    return () => {
      active = false;
    };
  }, [locale]);

  return dict;
}
