import 'server-only';
import { cache } from 'react';
import { createServerConfig, getContentBySlug } from '@mdhaps/sdk/server';
import type { Locale } from './config';
import { getRouting } from './routing';
import { localizedContent } from './translated-content';

// Share the same revision between metadata and the page for this render only.
// Draft previews use the separate uncached API.
export const publishedContent = cache(
  async (type: 'page' | 'post', slug: string, locale: Locale) => {
    const content = await getContentBySlug(
      type,
      slug,
      createServerConfig({ revalidate: 60 }),
      locale
    );
    if (!content) return null;
    const [localized, { languages }] = await Promise.all([
      localizedContent(content, locale),
      getRouting(),
    ]);
    return {
      content,
      ...localized,
      contentLocale: localized.translated ? locale : languages.primary,
    };
  }
);
