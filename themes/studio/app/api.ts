import { notFound } from 'next/navigation';

import type { ContentTypeName, TypedContent } from '../content';

import type { Locale } from './i18n';

async function read<T>(path: string): Promise<T | null> {
  const base =
    process.env.MDHAPS_API_URL ||
    (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8020') + '/api';
  const response = await fetch(base.replace(/\/$/, '') + path, {
    cache: 'no-store',
    redirect: 'error',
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
