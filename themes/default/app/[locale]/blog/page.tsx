import type { Metadata } from 'next';
import Link from 'next/link';
import { redirect } from 'next/navigation';
import type { UrlObject } from 'url';
import { AlertCircle, PenSquare, Tag, X } from 'lucide-react';
import { getContent, createServerConfig } from '@mdhaps/sdk/server';
import { PostCard } from '@/components/post-card';
import { adminUrl } from '@/lib/admin-url';
import { getImageMetadata } from '@/lib/media';
import { Pagination } from '@/components/pagination';
import { getDictionary } from '@/lib/i18n/get-dictionary';
import { format } from '@/lib/i18n/format';
import { getRouting } from '@/lib/i18n/routing';
import { localeOrDefault, requireLocale } from '@/lib/i18n/require-locale';

// Pagination and tag filters depend on the request. With on-demand locale
// generation, Next would otherwise try to cache a static response for all queries.
export const dynamic = 'force-dynamic';

interface PageProps {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ page?: string | string[]; tag?: string | string[] }>;
}

export async function generateMetadata({ params: route }: PageProps): Promise<Metadata> {
  const params = await route;
  const locale = localeOrDefault(params.locale);
  const dict = await getDictionary(locale);
  return {
    title: dict.blog.metaTitle,
    description: dict.blog.metaDescription,
    alternates: (await getRouting()).metadata(locale, '/blog'),
  };
}

const PAGE_SIZE = 9;

const first = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value);

export default async function BlogPage({ params: route, searchParams: queryParams }: PageProps) {
  const params = await route;
  const searchParams = await queryParams;
  const locale = requireLocale(params.locale);
  const { localizedHref } = await getRouting();
  const dict = await getDictionary(locale);
  const config = createServerConfig({ revalidate: 60 });

  const tag = (first(searchParams.tag) || '').trim().slice(0, 100);
  const requestedPage = Math.max(1, Number.parseInt(first(searchParams.page) || '1', 10) || 1);

  let posts: any[] = [];
  let total = 0;
  let pages = 0;
  let error: string | null = null;

  try {
    const response = await getContent('post', {
      locale,
      config,
      page: requestedPage,
      limit: PAGE_SIZE,
      status: 'published',
      tag,
    });
    posts = response.items || [];
    total = response.total || 0;
    pages = response.pages || 0;
  } catch (e) {
    error = e instanceof Error ? e.message : 'Failed to load posts';
  }

  // A page outside the range (a stale bookmark, a deleted post) is sent back
  // to the last valid page, keeping the tag filter in the URL.
  if (!error && total > 0 && requestedPage > pages) {
    const query = new URLSearchParams();
    if (tag) query.set('tag', tag);
    if (pages > 1) query.set('page', String(pages));
    const queryString = query.toString();
    redirect(`${localizedHref(locale, '/blog')}${queryString ? `?${queryString}` : ''}`);
  }

  const page = total > 0 ? Math.min(requestedPage, pages || 1) : 1;
  const images = await getImageMetadata(posts.map((p) => p.fields?.featured_image));

  // Page 1 keeps a clean canonical URL — no ?page=1
  const makeHref = (n: number): UrlObject => {
    const query: Record<string, string | number> = {};
    if (tag) query.tag = tag;
    if (n > 1) query.page = n;
    return { pathname: localizedHref(locale, '/blog'), query };
  };

  const cardLabels = {
    anonymous: dict.postCard.anonymous,
    noExcerpt: dict.postCard.noExcerpt,
    draft: dict.postCard.draft,
    minRead: dict.post.minRead,
  };

  return (
    <div className="shell py-10 sm:py-14">
      <div className="flex flex-wrap items-baseline gap-x-5 gap-y-2">
        <h1 className="display-title">{dict.blog.title}</h1>
        <p className="text-muted sm:text-lg">{dict.blog.subtitle}</p>
      </div>
      {tag && (
        <div className="mt-6 flex flex-wrap items-center gap-2 text-sm">
          <span className="inline-flex items-center gap-1.5 text-muted">
            <Tag className="h-4 w-4" aria-hidden="true" />
            {dict.blog.postsTagged}
          </span>
          <span className="rounded-full border border-border bg-surface-muted px-3 py-1 font-medium text-foreground">
            {tag}
          </span>
          <Link
            href={localizedHref(locale, '/blog')}
            aria-label={dict.blog.clearTagAria}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-sm font-medium text-primary transition-colors hover:text-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            {dict.blog.clear}
          </Link>
        </div>
      )}

      {error && (
        <div className="mx-auto mt-12 max-w-md rounded-xl border border-border bg-surface p-8 text-center shadow-card">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-danger/30 bg-danger/10">
            <AlertCircle className="h-6 w-6 text-danger" aria-hidden="true" />
          </div>
          <p className="mt-4 font-medium text-foreground">{dict.blog.errorTitle}</p>
          <p className="mt-2 text-sm text-muted">{dict.blog.errorText}</p>
          <div className="mt-5 flex flex-col items-center justify-center gap-2 sm:flex-row">
            <Link
              href={makeHref(requestedPage)}
              className="inline-flex items-center justify-center rounded-lg bg-primary px-5 py-2.5 text-sm font-medium text-primary-fg shadow-card transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {dict.blog.tryAgain}
            </Link>
            <Link
              href={localizedHref(locale, '/')}
              className="inline-flex items-center justify-center rounded-lg border border-border-strong bg-surface px-5 py-2.5 text-sm font-medium text-foreground shadow-card transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {dict.blog.goHome}
            </Link>
          </div>
        </div>
      )}

      {!error && posts.length === 0 && tag && (
        <div className="mx-auto mt-12 max-w-md rounded-xl border border-border bg-surface p-8 text-center shadow-card">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-surface-muted">
            <Tag className="h-6 w-6 text-muted" aria-hidden="true" />
          </div>
          <p className="mt-4 font-medium text-foreground">
            {format(dict.blog.emptyTagTitle, { tag })}
          </p>
          <p className="mt-2 text-sm text-muted">{dict.blog.emptyTagText}</p>
          <Link
            href={localizedHref(locale, '/blog')}
            className="mt-5 inline-flex items-center justify-center rounded-lg border border-border-strong bg-surface px-5 py-2.5 text-sm font-medium text-foreground shadow-card transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {dict.blog.viewAllPosts}
          </Link>
        </div>
      )}

      {!error && posts.length === 0 && !tag && (
        <div className="mx-auto mt-12 max-w-md rounded-xl border border-border bg-surface p-8 text-center shadow-card">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-surface-muted">
            <PenSquare className="h-6 w-6 text-muted" aria-hidden="true" />
          </div>
          <p className="mt-4 font-medium text-foreground">{dict.blog.emptyTitle}</p>
          <p className="mt-2 text-sm text-muted">{dict.blog.emptyText}</p>
          <a
            href={adminUrl}
            className="mt-5 inline-flex items-center justify-center rounded-lg bg-primary px-5 py-2.5 text-sm font-medium text-primary-fg shadow-card transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {dict.blog.goToAdmin}
          </a>
        </div>
      )}

      {!error && posts.length > 0 && (
        <>
          <div className="mt-8 grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3 lg:gap-x-8 lg:gap-y-12">
            {posts.map((post, index) => {
              const lead = index === 0 && page === 1 && !tag;
              return (
                <div key={post.id} className={lead ? 'col-span-full' : 'min-w-0'}>
                  <PostCard
                    post={post}
                    image={images[post.fields?.featured_image]}
                    locale={locale}
                    labels={cardLabels}
                    lead={lead}
                  />
                </div>
              );
            })}
          </div>
          <Pagination page={page} pages={pages} makeHref={makeHref} labels={dict.pagination} />
        </>
      )}
    </div>
  );
}
