import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { Eye } from 'lucide-react';
import { createServerConfig, getContentPreview } from '@mdhaps/sdk/server';
import { sanitizeRichText } from '@/lib/sanitize';
import { PageBlocks, startsWithHero } from '@/components/page-blocks';
import { PostHeading } from '@/components/post-heading';
import { getImageMetadata } from '@/lib/media';
import { formatDateLong } from '@/lib/posts';
import { getDictionary } from '@/lib/i18n/get-dictionary';
import { getContentTranslation, overlayTranslatedFields } from '@/lib/i18n/translated-content';
import { localeOrDefault, requireLocale } from '@/lib/i18n/require-locale';

export const dynamic = 'force-dynamic';
export const fetchCache = 'force-no-store';
export const revalidate = 0;

interface PreviewPageProps {
  params: Promise<{
    locale: string;
    type: string;
    slug: string;
  }>;
  searchParams: Promise<{
    preview_token?: string | string[];
  }>;
}

function textValue(value: unknown): string | undefined {
  return typeof value === 'string' && value.trim() ? value : undefined;
}

function previewToken(value: string | string[] | undefined): string | null {
  const token = Array.isArray(value) ? value[0] : value;
  return token?.trim() || null;
}

export async function generateMetadata({ params: route }: PreviewPageProps): Promise<Metadata> {
  const params = await route;
  const locale = localeOrDefault(params.locale);
  const dict = await getDictionary(locale);
  return {
    title: dict.preview.title,
    robots: {
      index: false,
      follow: false,
    },
  };
}

export default async function ContentPreviewPage({
  params: route,
  searchParams: queryParams,
}: PreviewPageProps) {
  const params = await route;
  const searchParams = await queryParams;
  const locale = requireLocale(params.locale);
  if (params.type !== 'post' && params.type !== 'page') {
    notFound();
  }

  const token = previewToken(searchParams.preview_token);
  if (!token) {
    notFound();
  }

  const translationPromise = getContentTranslation(params.type, params.slug, locale, {
    previewToken: token,
  });

  const [dict, content, translation] = await Promise.all([
    getDictionary(locale),
    getContentPreview(params.type, params.slug, token, createServerConfig()),
    translationPromise,
  ]);

  if (!content) {
    notFound();
  }

  const fields = overlayTranslatedFields(
    (content.fields || {}) as Record<string, unknown>,
    translation
  );
  const title = textValue(fields.title) || content.slug;
  const author = textValue(fields.author);
  const bodyHtml = textValue(fields.body) || textValue(fields.content) || '';
  const blocks = params.type === 'page' ? fields.blocks : undefined;
  const standalone = startsWithHero(blocks, bodyHtml);
  const featured = params.type === 'post' ? textValue(fields.featured_image) : '';
  const images = await getImageMetadata([featured]);

  return (
    <article className="py-10 sm:py-14">
      <div className="shell mb-10">
        <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-surface-muted px-5 py-4 text-sm">
          <span className="inline-flex items-center gap-2 font-semibold text-primary">
            <Eye className="size-4" aria-hidden="true" />
            {dict.preview.badge}
          </span>
          <span className="text-muted">{dict.preview.notice}</span>
        </div>
      </div>
      {params.type === 'post' && (
        <PostHeading
          slug={content.slug}
          title={title}
          body={bodyHtml}
          excerpt={textValue(fields.excerpt)}
          author={author}
          published={content.published_at}
          locale={locale}
          minRead={dict.post.minRead}
          src={featured}
          image={featured ? images[featured] : undefined}
        />
      )}
      <div className="column">
        {!standalone && params.type === 'page' && (
          <header className="mb-8">
            <h1 className="display-title">{title}</h1>
            {content.published_at && (
              <div className="mt-5 text-sm text-muted">
                <time dateTime={content.published_at}>
                  {formatDateLong(content.published_at, locale)}
                </time>
              </div>
            )}
          </header>
        )}
        {!standalone && (
          <div
            dir="auto"
            className="prose prose-lg max-w-none"
            dangerouslySetInnerHTML={{ __html: sanitizeRichText(bodyHtml) }}
          />
        )}
      </div>
      <PageBlocks
        title={title}
        preview={dict.preview.unsupported}
        value={blocks}
        standalone={standalone}
      />
    </article>
  );
}
