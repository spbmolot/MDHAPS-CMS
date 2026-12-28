import type { Metadata } from 'next';

import { alternates } from '../../default/lib/i18n/config';
import type { ContentTypeName } from '../content';

import { entry, siteLanguages } from './api';
import type { Locale } from './i18n';
import { localizedHref } from './routes';

function text(value: unknown) {
  return typeof value === 'string' && value.trim() ? value.trim() : undefined;
}

export async function pageMetadata(
  kind: ContentTypeName,
  slug: string,
  locale?: Locale,
  token?: string
): Promise<Metadata> {
  if (token) return { robots: { index: false, follow: false } };
  const [row, languages] = await Promise.all([
    entry(kind, slug, undefined, locale),
    siteLanguages(),
  ]);
  if (!row) return {};
  const fields = row.fields as unknown as Record<string, unknown>;
  const path = kind === 'page' ? (slug === 'home' ? '/' : '/' + slug) : '/' + kind + 's/' + slug;
  const published = row.published_locales ?? [];
  // The original on / and an explicit translation on /ru/home can differ.
  // Keep the unprefixed original accessible to existing installations.
  const links = alternates(
    languages,
    locale ?? languages.primary,
    (code) =>
      code === languages.primary && !published.includes(code) ? path : localizedHref(path, code),
    published
  );
  if (!locale && published.includes(languages.primary) && kind !== 'service') {
    return {
      title: text(row.meta?.title) ?? text(fields.title) ?? slug,
      description: text(row.meta?.description) ?? text(fields.summary),
      alternates: { canonical: path },
    };
  }
  return {
    title: text(row.meta?.title) ?? text(fields.meta_title) ?? text(fields.title) ?? slug,
    description:
      text(row.meta?.description) ??
      text(fields.meta_description) ??
      text(fields.summary) ??
      text(fields.excerpt),
    alternates: links,
  };
}
