import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { sanitizeRichText } from '@/lib/sanitize';
import { PageBlocks, startsWithHero } from '@/components/page-blocks';
import { formatDateLong } from '@/lib/posts';
import { publishedContent } from '@/lib/i18n/published-content';
import { localeOg } from '@/lib/i18n/config';
import { getRouting } from '@/lib/i18n/routing';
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
  // Metadata is optional. The page awaits the same result inside its error boundary.
  const result = await publishedContent('page', params.slug, locale).catch(() => null);
  if (!result) return {};
  const { content: page, seo } = result;
  const { title, description, ogTitle, ogDescription } = seo;

  return {
    title,
    description,
    alternates: (await getRouting()).metadata(locale, `/${page.slug}`, result.publishedLocales),
    openGraph: {
      type: 'article',
      title: ogTitle ?? title,
      description: ogDescription ?? description,
      publishedTime: page.published_at ?? undefined,
      locale: localeOg[result.contentLocale],
    },
  };
}

export default async function ContentPage({ params: route }: PageProps) {
  const params = await route;
  const locale = requireLocale(params.locale);
  const result = await publishedContent('page', params.slug, locale);
  if (!result) notFound();

  const { content: page, fields } = result;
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
