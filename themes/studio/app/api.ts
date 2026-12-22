import { notFound } from 'next/navigation';

import type { ContentTypeName, TypedContent } from '../content';

import type { Locale } from './i18n';

async function read<T>(path: string, body?: object): Promise<T | null> {
  const base =
    process.env.MDHAPS_API_URL ||
    (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8020') + '/api';
  const response = await fetch(base.replace(/\/$/, '') + path, {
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

export async function entry<K extends ContentTypeName>(
  kind: K,
  slug: string,
  token?: string,
  locale?: Locale
) {
  if (typeof slug !== 'string' || !/^[a-z0-9-]+$/.test(slug)) return null;
  const path = '/content/' + kind + '/' + encodeURIComponent(slug);
  if (kind === 'service' && !token) {
    return read<TypedContent<K>>(path + '?studio_locale=' + (locale ?? 'ru'));
  }
  const query = token ? '?draft_token=' + encodeURIComponent(token) : '';
  const row = await read<TypedContent<K>>(path + query);
  if (row && locale) {
    const translation = await read<{ fields: Partial<TypedContent<K>['fields']> }>(
      '/i18n' + path + '/translations/' + locale + query
    );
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
        const source = row.fields.blocks;
        overlay.blocks = overlay.blocks.map((block, index) => {
          const item = source[index];
          if (!item || item.type !== block?.type || !('_design' in item)) return block;
          return { ...block, _design: item._design };
        });
      }
      row.fields = { ...row.fields, ...overlay };
    }
  }
  return row;
}

export async function settings() {
  type Menu = { label: string; url: string };
  const site = await read<{ siteName: string; footerText: string; menus: { main?: Menu[] } }>(
    '/settings/theme'
  );
  if (!site) notFound();
  return site;
}

type ServiceCard = { slug: string; title: string; duration: string };

/** All grids on a page share the same public lookup, including in page preview. */
export async function serviceCards(slugs: string[], locale: Locale) {
  const unique = [
    ...new Set(
      slugs.filter(
        (s) => typeof s === 'string' && s.length <= 255 && /^[a-z0-9]+(-+[a-z0-9]+)*$/.test(s)
      )
    ),
  ];
  const cards = new Map<string, ServiceCard>();
  for (let i = 0; i < unique.length; i += 100) {
    const page = await read<{ items: (ServiceCard | null)[] }>('/public/studio/services', {
      slugs: unique.slice(i, i + 100),
      locale,
    });
    if (!page) throw new Error('Studio catalogue API is unavailable');
    for (const card of page.items) {
      if (card) cards.set(card.slug, card);
    }
  }
  return cards;
}
