import 'server-only';
import type { Dictionary } from './dictionaries/en';
import type { Locale } from './config';

/**
 * Server-side dictionary loading. Each locale is its own module, so the
 * dynamic import both code-splits it and caches it — repeated calls within
 * a process cost a Map lookup and an already-resolved promise.
 */
const loaders: Record<Locale, () => Promise<{ default: Dictionary }>> = {
  en: () => import('./dictionaries/en'),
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

const cache = new Map<Locale, Promise<Dictionary>>();

export async function getDictionary(locale: Locale): Promise<Dictionary> {
  let promise = cache.get(locale);
  if (!promise) {
    promise = loaders[locale]().then((module) => module.default);
    cache.set(locale, promise);
  }
  return promise;
}
