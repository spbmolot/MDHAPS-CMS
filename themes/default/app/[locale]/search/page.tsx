import type { Metadata } from 'next';
import { headers } from 'next/headers';
import { redirect } from 'next/navigation';
import Link from 'next/link';
import type { UrlObject } from 'url';
import { AlertCircle, ArrowUpRight, SearchX } from 'lucide-react';
import { createServerConfig, searchContent, getContent } from '@mdhaps/sdk/server';
import type { SearchHit } from '@mdhaps/sdk';
import { Cover } from '@/components/cover';
import { getImageMetadata } from '@/lib/media';
import { SearchPageForm } from '@/components/search-page-form';
import { Pagination } from '@/components/pagination';
import { formatDateShort } from '@/lib/posts';
import { getDictionary } from '@/lib/i18n/get-dictionary';
import { format } from '@/lib/i18n/format';
import type { Locale } from '@/lib/i18n/config';
import { getRouting } from '@/lib/i18n/routing';
import { localeOrDefault, requireLocale } from '@/lib/i18n/require-locale';
import type { Dictionary } from '@/lib/i18n/dictionaries/en';

// Results depend on the query: rendered on every request
export const dynamic = 'force-dynamic';

const PAGE_SIZE = 20;
// Single post index, capped by pagination.maxTotalHits in the API search settings.
const SEARCH_WINDOW = 1000;

interface PageProps {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ q?: string | string[]; page?: string }>;
}

export async function generateMetadata({ params: route }: PageProps): Promise<Metadata> {
  const params = await route;
  const locale = localeOrDefault(params.locale);
  const dict = await getDictionary(locale);
  return { title: dict.search.metaTitle };
}

// Meilisearch wraps matches in <mark>…</mark> but leaves the rest of the text
// unescaped, so it is split into text nodes instead of being used as HTML.
// The <mark> styling lives in globals.css and reads the accent token.
function Highlighted({ text }: { text: string }) {
  const parts = text.split(/<mark>(.*?)<\/mark>/g);
  return <>{parts.map((part, i) => (i % 2 === 1 ? <mark key={i}>{part}</mark> : part))}</>;
}

async function Hit({ hit, locale }: { hit: SearchHit; locale: Locale }) {
  const { localizedHref } = await getRouting();
  const formatted = hit._formatted || {};
  const title = formatted.title || hit.title || hit.slug;
  // the field where the words were found, else the excerpt
  const snippet =
    [formatted.excerpt, formatted.body].find((text) => text?.includes('<mark>')) ||
    formatted.excerpt ||
    formatted.body;
  return (
    <li className="py-7">
      <h2 className="text-2xl font-semibold tracking-tight text-foreground">
        <Link
          href={localizedHref(locale, `/blog/${hit.slug}`)}
          className="rounded-sm transition-colors hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <Highlighted text={title} />
        </Link>
      </h2>
      {snippet && (
        <p className="mt-2 leading-relaxed text-muted line-clamp-3">
          <Highlighted text={snippet} />
        </p>
      )}
      {hit.published_at && (
        <time dateTime={hit.published_at} className="mt-2 block text-sm text-muted">
          {formatDateShort(hit.published_at, locale)}
        </time>
      )}
    </li>
  );
}

/** "Recent posts" links for the empty states — what to read while thinking of a query */
async function RecentPosts({ locale, dict }: { locale: Locale; dict: Dictionary }) {
  const { localizedHref } = await getRouting();
  try {
    const response = await getContent('post', {
      locale,
      config: createServerConfig({ revalidate: 60 }),
      limit: 5,
      status: 'published',
    });
    const posts: any[] = response.items || [];
    if (posts.length === 0) return null;
    const images = await getImageMetadata(posts.map((post) => post.fields?.featured_image));
    return (
      <div className="mt-12">
        <h2 className="section-title">{dict.search.recentPosts}</h2>
        <ul className="mt-6 divide-y divide-border border-y border-border">
          {posts.map((post) => (
            <li key={post.id}>
              <Link
                href={localizedHref(locale, `/blog/${post.slug}`)}
                className="group flex items-center gap-4 py-4 transition-colors hover:text-primary sm:gap-6"
              >
                <div aria-hidden="true" className="w-20 shrink-0 sm:w-24">
                  <Cover
                    slug={post.slug}
                    title=""
                    src={post.fields?.featured_image}
                    metadata={images[post.fields?.featured_image]}
                  />
                </div>
                <span className="flex-1 font-semibold tracking-tight sm:text-lg">
                  {post.fields?.title || post.slug}
                </span>
                <ArrowUpRight aria-hidden="true" className="size-5 shrink-0 rtl:-rotate-90" />
              </Link>
            </li>
          ))}
        </ul>
      </div>
    );
  } catch {
    return null;
  }
}

// The API counts searches in the analytics per visitor (and skips bots): pass on
// who is searching, not the theme's own server. The API trusts X-Forwarded-For
// only from 127.0.0.1, where the theme runs.
async function visitorHeaders(): Promise<Record<string, string>> {
  const incoming = await headers();
  const result: Record<string, string> = {};
  const userAgent = incoming.get('user-agent');
  const forwardedFor = incoming.get('x-forwarded-for');
  if (userAgent) result['User-Agent'] = userAgent;
  if (forwardedFor) result['X-Forwarded-For'] = forwardedFor;
  if (incoming.get('dnt') === '1') result.DNT = '1';
  if (incoming.get('sec-gpc') === '1') result['Sec-GPC'] = '1';
  return result;
}

export default async function SearchPage({ params: route, searchParams: queryParams }: PageProps) {
  const params = await route;
  const searchParams = await queryParams;
  const locale = requireLocale(params.locale);
  const { localizedHref } = await getRouting();
  const dict = await getDictionary(locale);

  const raw = Array.isArray(searchParams.q) ? searchParams.q[0] : searchParams.q;
  const query = (raw || '').trim().slice(0, 200);
  const page = Math.max(1, Number.parseInt(searchParams.page || '1', 10) || 1);

  let result: Awaited<ReturnType<typeof searchContent>> = null;
  let error: string | null = null;
  if (query) {
    try {
      result = await searchContent(query, {
        config: createServerConfig(),
        contentType: 'post', // the theme has pages for posts only
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
        locale,
        headers: await visitorHeaders(),
      });
      if (!result) error = dict.search.unavailable;
    } catch {
      error = dict.search.failed;
    }
  }

  const pages = result ? Math.ceil(result.total / PAGE_SIZE) : 0;

  if (result && result.total > 0 && pages >= 1 && page > pages && result.hits.length === 0) {
    const redirectParams = new URLSearchParams();
    redirectParams.set('q', query);
    redirectParams.set('page', String(pages));
    redirect(`${localizedHref(locale, '/search')}?${redirectParams.toString()}`);
  }
  const makeHref = (n: number): UrlObject => ({
    pathname: localizedHref(locale, '/search'),
    query: { q: query, page: n },
  });

  return (
    <div className="py-12 sm:py-16">
      <div className="column">
        <h1 className="display-title">{dict.search.title}</h1>
        <p className="mt-4 text-muted sm:text-lg">{dict.search.subtitle}</p>

        <SearchPageForm
          initialQuery={query}
          action={localizedHref(locale, '/search')}
          labels={{
            placeholder: dict.search.placeholder,
            inputAriaLabel: dict.search.inputAriaLabel,
            button: dict.search.button,
          }}
        />

        {error && (
          <div className="mt-8 flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 p-4">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden="true" />
            <div>
              <p className="font-medium text-foreground">{error}</p>
              <p className="mt-1 text-sm text-muted">
                {dict.search.persistPre}
                <Link
                  href={localizedHref(locale, '/blog')}
                  className="rounded-sm text-primary underline underline-offset-2 transition-colors hover:text-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {dict.search.persistLink}
                </Link>
                {dict.search.persistPost}
              </p>
            </div>
          </div>
        )}

        {!query && !error && (
          <>
            <p className="mt-4 text-sm text-muted">{dict.search.hint}</p>
            <RecentPosts locale={locale} dict={dict} />
          </>
        )}

        {result && (
          <>
            <p className="mt-10 border-b border-border pb-4 text-base font-semibold">
              {result.total === 0
                ? format(dict.search.nothingFound, { query })
                : format(dict.search.found, {
                    total:
                      result.total === SEARCH_WINDOW
                        ? `\u2066${result.total.toLocaleString(locale)}+\u2069`
                        : result.total,
                  })}
            </p>

            {result.total === 0 && (
              <>
                <div className="mt-6 flex items-start gap-3 rounded-2xl bg-surface-muted p-6">
                  <SearchX className="mt-0.5 h-5 w-5 shrink-0 text-muted" aria-hidden="true" />
                  <div className="text-muted">
                    <p>{dict.search.noMatchTitle}</p>
                    <ul className="mt-2 list-disc space-y-1 ps-5">
                      <li>{dict.search.tipShorter}</li>
                      <li>{dict.search.tipSpelling}</li>
                      <li>{dict.search.tipSynonyms}</li>
                    </ul>
                  </div>
                </div>
                <RecentPosts locale={locale} dict={dict} />
              </>
            )}

            {result.hits.length > 0 && (
              <ul className="divide-y divide-border">
                {result.hits.map((hit) => (
                  <Hit key={hit.id} hit={hit} locale={locale} />
                ))}
              </ul>
            )}

            <Pagination page={page} pages={pages} makeHref={makeHref} labels={dict.pagination} />
          </>
        )}
      </div>
    </div>
  );
}
