import { notFound } from 'next/navigation';
import { cache } from 'react';

import { readServiceCards, type ServicePage } from '../../../packages/visual/services';
import { translatedBlocks } from '../../default/lib/i18n/block-design';
import { readLanguages } from '../../default/lib/i18n/languages';
import type { ContentTypeName, TypedContent } from '../content';

import { defaultLocale, type Locale } from './i18n';

function apiUrl() {
  const base =
    process.env.MDHAPS_API_URL ||
    (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8020') + '/api';
  return base.replace(/\/$/, '');
}

export const siteLanguages = cache(() => readLanguages(apiUrl(), defaultLocale));

async function read<T>(path: string, body?: object): Promise<T | null> {
  const response = await fetch(apiUrl() + path, {
    cache: 'no-store',
    redirect: 'error',
    ...(body && {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error('CMS HTTP ' + response.status);
  return response.json();
}

type Detail<K extends ContentTypeName> = TypedContent<K> & { published_locales?: string[] };

export const entry = cache(async function entry<K extends ContentTypeName>(
  kind: K,
  slug: string,
  token?: string,
  locale?: Locale
) {
  if (typeof slug !== 'string' || !/^[a-z0-9-]+$/.test(slug)) return null;
  const path = '/content/' + kind + '/' + encodeURIComponent(slug);
  if (token !== undefined && (typeof token !== 'string' || !token || token.length > 4096))
    return null;
  const query = token ? '?draft_token=' + encodeURIComponent(token) : '';
  const params = new URLSearchParams(query);
  if (token) params.set('require_preview', 'true');
  if (kind === 'service') {
    params.set('studio_locale', locale ?? (await siteLanguages()).primary);
    return read<Detail<K>>(path + '?' + params);
  }
  const row = await read<Detail<K>>(path + (params.size ? '?' + params : ''));
  if (
    row &&
    locale &&
    (token || !row.published_locales || row.published_locales.includes(locale))
  ) {
    const translation = await read<{
      fields: Partial<TypedContent<K>['fields']>;
      meta?: TypedContent<K>['meta'];
    }>('/i18n' + path + '/translations/' + locale + query);
    if (translation) {
      const overlay = Object.fromEntries(
        Object.entries(translation.fields).filter(
          ([, value]) =>
            value != null && value !== '' && (!Array.isArray(value) || value.length > 0)
        )
      );
      // Studio translations contain complete block lists. Share visual settings only
      // for matching blocks, without replacing translated headings or copy.
      if ('blocks' in row.fields && Array.isArray(overlay.blocks)) {
        overlay.blocks = translatedBlocks(row.fields.blocks, overlay.blocks, true);
      }
      row.fields = { ...row.fields, ...overlay };
      row.meta = translation.meta;
    }
  }
  return row;
});

// Metadata and the layout share one snapshot for this render only. The next
// request must still see an updated menu, theme switch or a missing manifest.
export const settings = cache(async function settings() {
  type Menu = { label: string; url: string };
  const site = await read<{
    globalStyles?: unknown;
    siteName: string;
    footerText: string;
    menus: { main?: Menu[] };
  }>('/settings/theme');
  if (!site) notFound();
  return site;
});

/** All grids on a page share the same public lookup, including in page preview. */
export function serviceCards(slugs: string[], locale: Locale) {
  return readServiceCards(slugs, locale, (body) =>
    read<ServicePage>('/public/studio/services', body)
  );
}
