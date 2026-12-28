import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { getContentBySlug, createServerConfig } from '@mdhaps/sdk/server';
import { sanitizeRichText } from '@/lib/sanitize';
import { parseTags } from '@/lib/posts';
import { PostCard } from '@/components/post-card';
import { PostHeading } from '@/components/post-heading';
import { getImageMetadata } from '@/lib/media';
import { Comments } from '@/components/comments';
import { getDictionary } from '@/lib/i18n/get-dictionary';
import { localizedContent } from '@/lib/i18n/translated-content';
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
  // Errors are swallowed here on purpose: error.tsx does not catch exceptions
  // from generateMetadata, and the page component repeats the same fetch —
  // if the API is down it throws there instead, where the error boundary
  // does work. Metadata is a bonus; it must never decide the page's fate.
  const post = await getContentBySlug(
    'post',
    params.slug,
    createServerConfig({ revalidate: 60 })
  ).catch(() => null);
  if (!post) return {};
  const { title, description, ogTitle, ogDescription } = (await localizedContent(post, locale)).seo;

  return {
    title,
    description,
    alternates: (await getRouting()).metadata(
      locale,
      `/blog/${post.slug}`,
      post.published_locales ?? []
    ),
    openGraph: {
      type: 'article',
      title: ogTitle ?? title,
      description: ogDescription ?? description,
      publishedTime: post.published_at ?? undefined,
      // metadata openGraph objects replace rather than merge, so the layout's
      // og:locale must be repeated here
      locale: localeOg[locale],
    },
  };
}

export default async function PostPage({ params: route }: PageProps) {
  const params = await route;
  const locale = requireLocale(params.locale);
  const { localizedHref } = await getRouting();
  const dict = await getDictionary(locale);
  const config = createServerConfig({ revalidate: 60 });
  const post = await getContentBySlug('post', params.slug, config);

  if (!post) {
    notFound();
  }

  // The translation fetch is deduplicated with the one in generateMetadata
  // (same URL, same render pass), so this overlay costs no extra request.
  const fields = (await localizedContent(post, locale)).fields as Record<string, string>;
  const tags = parseTags(fields.tags);
  const title = fields.title || post.slug;
  const author = fields.author || dict.postCard.anonymous;
  const bodyHtml = fields.body || fields.content || '';

  // The API ranks across the entire archive. Fetch the two labels and at
  // most three related cards, without downloading unrelated article bodies.
  const neighbours: {
    newer?: { slug: string; fields: { title?: string } };
    older?: { slug: string; fields: { title?: string } };
  } = {};
  let related: Array<{ id: string; slug: string; fields: Record<string, string> }> = [];
  try {
    const response = await fetch(
      `${config.apiUrl}/content/post/${encodeURIComponent(post.slug)}/navigation?locale=${encodeURIComponent(locale)}`,
      { next: { revalidate: 60, tags: ['content-post', 'content'] } }
    );
    if (response.ok) {
      const data = await response.json();
      neighbours.newer = data.newer;
      neighbours.older = data.older;
      related = data.related;
    }
  } catch {
    // A navigation outage must not hide a readable article.
  }

  const images = await getImageMetadata([
    fields.featured_image,
    ...related.map((entry) => entry.fields?.featured_image),
  ]);
  const cardLabels = {
    anonymous: dict.postCard.anonymous,
    noExcerpt: dict.postCard.noExcerpt,
    draft: dict.postCard.draft,
    minRead: dict.post.minRead,
  };

  // JSON-LD: serialize statically and neutralize "</" so the script element
  // can never be broken out of, whatever ends up in the fields.
  const jsonLd = JSON.stringify({
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: title,
    description: fields.excerpt || undefined,
    datePublished: post.published_at || undefined,
    inLanguage: locale,
    author: {
      '@type': 'Person',
      name: author,
    },
  }).replace(/<\//g, '<\\/');

  return (
    <article className="py-8 sm:py-10">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd }} />

      <div className="shell">
        <Link
          href={localizedHref(locale, '/blog')}
          className="group mb-6 inline-flex items-center gap-1.5 rounded-lg text-sm font-medium text-muted transition-colors hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ArrowLeft
            className="h-4 w-4 transition-transform rtl:rotate-180 group-hover:-translate-x-0.5"
            aria-hidden="true"
          />
          {dict.post.backToBlog}
        </Link>
      </div>
      <PostHeading
        slug={post.slug}
        title={title}
        body={bodyHtml}
        author={fields.author}
        excerpt={fields.excerpt}
        published={post.published_at}
        locale={locale}
        minRead={dict.post.minRead}
        src={fields.featured_image}
        image={images[fields.featured_image]}
      />
      <div className="column">
        <div
          dir="auto"
          className="prose prose-lg max-w-none"
          dangerouslySetInnerHTML={{ __html: sanitizeRichText(bodyHtml) }}
        />

        {tags.length > 0 && (
          <div className="mt-10 border-t border-border pt-8">
            <div className="flex flex-wrap gap-2">
              {tags.map((tag) => (
                <Link
                  key={tag}
                  href={{ pathname: localizedHref(locale, '/blog'), query: { tag } }}
                  className="tag"
                >
                  {tag}
                </Link>
              ))}
            </div>
          </div>
        )}

        {(neighbours.older || neighbours.newer) && (
          <nav
            aria-label={dict.post.morePosts}
            className="mt-10 grid gap-4 border-t border-border pt-8 sm:grid-cols-2"
          >
            {neighbours.older ? (
              <Link
                href={localizedHref(locale, `/blog/${neighbours.older.slug}`)}
                className="group rounded-2xl border border-border bg-surface p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-border-strong hover:shadow-card-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <span className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-muted">
                  <ArrowLeft
                    className="h-3.5 w-3.5 transition-transform rtl:rotate-180 group-hover:-translate-x-0.5"
                    aria-hidden="true"
                  />
                  {dict.post.previousPost}
                </span>
                <span className="mt-2 block font-semibold leading-snug text-foreground line-clamp-2">
                  {neighbours.older.fields?.title || neighbours.older.slug}
                </span>
              </Link>
            ) : (
              <span aria-hidden="true" className="hidden sm:block" />
            )}
            {neighbours.newer ? (
              <Link
                href={localizedHref(locale, `/blog/${neighbours.newer.slug}`)}
                className="group rounded-2xl border border-border bg-surface p-5 text-end shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-border-strong hover:shadow-card-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <span className="flex items-center justify-end gap-1.5 text-xs font-medium uppercase tracking-wide text-muted">
                  {dict.post.nextPost}
                  <ArrowRight
                    className="h-3.5 w-3.5 transition-transform rtl:rotate-180 group-hover:translate-x-0.5"
                    aria-hidden="true"
                  />
                </span>
                <span className="mt-2 block font-semibold leading-snug text-foreground line-clamp-2">
                  {neighbours.newer.fields?.title || neighbours.newer.slug}
                </span>
              </Link>
            ) : (
              <span aria-hidden="true" className="hidden sm:block" />
            )}
          </nav>
        )}
        <Comments key={post.slug} slug={post.slug} locale={locale} labels={dict.comments} />
      </div>

      {related.length > 0 && (
        <section aria-labelledby="related-posts" className="shell mt-14">
          <h2 id="related-posts" className="section-title">
            {dict.post.relatedPosts}
          </h2>
          <div className="mt-6 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {related.map((item) => (
              <PostCard
                key={item.id}
                post={item}
                image={images[item.fields?.featured_image]}
                locale={locale}
                labels={cardLabels}
                showTags={false}
              />
            ))}
          </div>
        </section>
      )}
    </article>
  );
}

// Generate the first request for each language and slug on demand (ISR).
export function generateStaticParams() {
  return [];
}
