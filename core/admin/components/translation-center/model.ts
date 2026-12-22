import type { TFunction } from '@/lib/i18n';
import type { centerLabels } from './labels';

export const states = ['stale', 'unknown', 'missing', 'draft', 'review', 'published'] as const;
export type State = (typeof states)[number];
export type Cell = {
  state: State;
  status: 'draft' | 'review' | 'published' | null;
  source_version: number | null;
  version: number | null;
};
export type Language = { code: string; name: string; native_name: string; is_default: boolean };
export type Entry = {
  id: string;
  content_type: string;
  slug: string;
  title: string;
  status: string;
  version: number;
  translations: Partial<Record<string, Cell>>;
};
export type Center = {
  total: number;
  page: number;
  page_size: number;
  locales: Language[];
  default_locale: Language | null;
  content_types: string[];
  counts: Record<State, number>;
  items: Entry[];
};

export function stateText(state: State, l: (typeof centerLabels)['en'], t: TFunction) {
  if (state === 'draft') return t('common.draft');
  if (state === 'review') return t('translations.statusReview');
  return l[state];
}

export function needsReview(row: Entry, locales: Language[]) {
  return locales.filter(({ code }) => {
    const state = row.translations[code]?.state;
    return state === 'stale' || state === 'unknown';
  });
}

export function entryQuery(row: Entry) {
  return new URLSearchParams({ type: row.content_type, slug: row.slug });
}
