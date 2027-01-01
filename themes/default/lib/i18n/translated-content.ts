import 'server-only';
import type { Content } from '@mdhaps/sdk';
import { contentCacheTags, createServerConfig } from '@mdhaps/sdk/server';
import { translatedBlocks } from './block-design';
import type { Locale } from './config';

/**
 * Public translation of one content item, as the API serves it from
 * GET /api/i18n/content/{type}/{slug}/translations/{locale}. Anonymous
 * callers only ever see published translations of published content;
 * everything else (missing, draft, error) is a 404/5xx and means
 * "fall back to the original".
 */
export interface ContentTranslation {
  fields?: Record<string, unknown> | null;
  meta?: Record<string, unknown> | null;
  status?: string;
  locale_code?: string;
}

export interface ContentTranslationOptions {
  previewToken?: string | null;
}

/**
 * Fetch the published translation for a piece of content. Returns null when
 * there is nothing usable — any 404, server error or network failure is
 * deliberately swallowed: a missing translation must never take the page
 * down, the original content is the fallback.
 *
 * Caching matches the rest of the content: ISR tags shared with the post
 * itself plus the same 60 s revalidation, so the API's revalidation hooks
 * refresh translations together with everything else. Preview requests carry
 * the draft token instead and are deliberately uncached.
 */
export async function getContentTranslation(
  contentType: string,
  slug: string,
  locale: Locale,
  options?: ContentTranslationOptions
): Promise<ContentTranslation | null> {
  const { apiUrl } = createServerConfig();
  const previewToken = options?.previewToken?.trim();
  const path = [
    apiUrl,
    'i18n',
    'content',
    encodeURIComponent(contentType),
    encodeURIComponent(slug),
    'translations',
    encodeURIComponent(locale),
  ].join('/');
  const query = previewToken
    ? `?${new URLSearchParams({ draft_token: previewToken }).toString()}`
    : '';
  try {
    const response = previewToken
      ? await fetch(`${path}${query}`, { cache: 'no-store' })
      : await fetch(path, {
          next: {
            revalidate: 60,
            tags: contentCacheTags(contentType, slug),
          },
        });
    if (!response.ok) return null;
    const data = (await response.json()) as ContentTranslation;
    if (!data || typeof data !== 'object' || !data.fields) return null;
    // Older APIs may omit these attributes. Never use an explicitly different
    // language or an unpublished translation on a public page.
    if (data.locale_code !== undefined && data.locale_code !== locale) return null;
    if (!previewToken && data.status !== undefined && data.status !== 'published') return null;
    return data;
  } catch {
    return null;
  }
}

const filled = (value: unknown): string | undefined =>
  typeof value === 'string' && value.trim() ? value.trim() : undefined;

/**
 * Resolve the same published translation for the body and for metadata.
 * A translated title or excerpt takes precedence over SEO in another language.
 * Within a language prefer an explicit editor override, then the SEO plugin,
 * then the article itself. Older editors copied the headline and excerpt to
 * meta automatically, so those exact copies should not mask the plugin.
 */
export async function localizedContent(content: Content, locale: Locale) {
  const { fields, meta, slug } = content;
  // Detail responses list live translations. Older APIs may omit the list.
  // Preview uses its own uncached request and can still show draft translations.
  let translation: ContentTranslation | null = null;
  if (!content.published_locales || content.published_locales.includes(locale)) {
    const inline = content.published_translation;
    translation =
      content.status === 'published' &&
      inline?.locale_code === locale &&
      inline.status === 'published' &&
      inline.fields
        ? inline
        : await getContentTranslation(content.content_type_id, slug, locale);
  }
  const customTitle = meta?.title === (fields.title ?? slug) ? undefined : filled(meta?.title);
  const customDescription =
    meta?.description === (fields.excerpt ?? fields.meta_description)
      ? undefined
      : filled(meta?.description);

  return {
    translated: translation !== null,
    // A legacy API may omit the list, or the selected translation may have
    // been withdrawn between the detail and fallback requests.
    publishedLocales: translation
      ? (content.published_locales ?? [locale])
      : (content.published_locales ?? []).filter((code) => code !== locale),
    fields: overlayTranslatedFields(fields, translation),
    seo: {
      ogTitle:
        filled(translation?.meta?.og_title) ?? (translation ? undefined : filled(meta?.og_title)),
      ogDescription:
        filled(translation?.meta?.og_description) ??
        (translation ? undefined : filled(meta?.og_description)),
      title:
        filled(translation?.meta?.title) ??
        filled(translation?.fields?.meta_title) ??
        filled(translation?.fields?.title) ??
        customTitle ??
        filled(fields.meta_title) ??
        filled(fields.title) ??
        slug,
      description:
        filled(translation?.meta?.description) ??
        filled(translation?.fields?.meta_description) ??
        filled(translation?.fields?.excerpt) ??
        customDescription ??
        filled(fields.meta_description) ??
        filled(fields.excerpt),
    },
  };
}

/**
 * Overlay a translation onto the original fields: a translated field wins
 * when it is a non-empty string, array or object, or a number/boolean that
 * is actually present. Anything missing (null/undefined/absent key) falls
 * back to the original. The original object is never mutated.
 *
 * Note: number 0 and boolean false are valid translated values, not
 * "emptiness" — custom fields of types number/boolean store exactly these
 * primitives, so presence (not truthiness) decides. NaN is theoretical here
 * (JSON cannot carry it), so typeof checks suffice.
 */
export function overlayTranslatedFields(
  original: Record<string, unknown>,
  translation: ContentTranslation | null
): Record<string, unknown> {
  if (!translation?.fields) return original;
  const merged: Record<string, unknown> = { ...original };
  for (const [key, value] of Object.entries(translation.fields)) {
    if (filled(value) !== undefined) {
      merged[key] = value;
    } else if (Array.isArray(value) && value.length > 0) {
      merged[key] = key === 'blocks' ? translatedBlocks(original.blocks, value, false) : value;
    } else if (value && typeof value === 'object' && Object.keys(value).length > 0) {
      // The translated object replaces the original in full, just like a block list.
      merged[key] = value;
    } else if (typeof value === 'number' || typeof value === 'boolean') {
      // custom fields of type number/boolean: 0 and false are real values
      merged[key] = value;
    }
  }
  return merged;
}
