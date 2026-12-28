import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { getContentBySlug, createServerConfig } from '@mdhaps/sdk/server';
import { sanitizeRichText } from '@/lib/sanitize';
import { PageBlocks, startsWithHero } from '@/components/page-blocks';
import { formatDateLong } from '@/lib/posts';
import { localizedContent } from '@/lib/i18n/translated-content';
import { localeAlternates, localeOg, localizedHref } from '@/lib/i18n/config';
import { localeOrDefault, requireLocale } from '@/lib/i18n/require-locale';

export const revalidate = 60;

interface PageProps {
  params: Promise<{
    locale: string;
    slug: string;
  }>;
}

export async function generateMetadata({ params: route }: PageProps): Promise<Metadata> {
  const params = await route;
  const locale = localeOrDefault(params.locale);
  // Errors are swallowed here on purpose — see the blog post page: metadata
  // must never decide the page's fate, the page component repeats the fetch
  // inside the error boundary's reach.
  const page = await getContentBySlug(
    'page',
    params.slug,
    createServerConfig({ revalidate: 60 })
  ).catch(() => null);
  if (!page) return {};
  const { title, description, ogTitle, ogDescription } = (await localizedContent(page, locale)).seo;
  const canonicalPath = localizedHref(locale, `/${page.slug}`);
  return {
    title,
    description,
    alternates: {
      canonical: canonicalPath,
      languages: localeAlternates(`/${page.slug}`),
    },
    openGraph: {
      type: 'article',
      title: ogTitle ?? title,
      description: ogDescription ?? description,
      publishedTime: page.published_at ?? undefined,
      locale: localeOg[locale],
    },
  };
}

export default async function ContentPage({ params: route }: PageProps) {
  const params = await route;
  const locale = requireLocale(params.locale);
  const config = createServerConfig({ revalidate: 60 });
  const page = await getContentBySlug('page', params.slug, config);

  if (!page) {
    notFound();
  }

  const { fields } = await localizedContent(page, locale);
  const title = typeof fields.title === 'string' && fields.title ? fields.title : page.slug;
  const bodyHtml =
    [fields.body, fields.content].find((v): v is string => typeof v === 'string' && !!v) ?? '';
  const standalone = startsWithHero(fields.blocks, bodyHtml);

  return (
    <article className="py-10 sm:py-14">
      {!standalone && (
        <div className="column">
          <header className="mb-8">
            <h1 className="display-title">{title}</h1>
            {page.published_at && (
              <div className="mt-5 text-sm text-muted">
                <time dateTime={page.published_at}>
                  {formatDateLong(page.published_at, locale)}
                </time>
              </div>
            )}
          </header>

          <div
            dir="auto"
            className="prose prose-lg max-w-none"
            dangerouslySetInnerHTML={{ __html: sanitizeRichText(bodyHtml) }}
          />
        </div>
      )}
      <PageBlocks title={title} value={fields.blocks} standalone={standalone} />
    </article>
  );
}

// Avoid expanding every page into every active locale during a build.
export function generateStaticParams() {
  return [];
}
