import Link from 'next/link';
import type { ImageMetadata } from '@mdhaps/sdk';
import { ArrowUpRight, Clock3 } from 'lucide-react';
import { Cover } from './cover';
import { format } from '@/lib/i18n/format';
import { plainExcerpt } from '@/lib/sanitize';
import { parseTags, formatDateShort, readingTimeMinutes } from '@/lib/posts';
import type { Locale } from '@/lib/i18n/config';
import { getRouting } from '@/lib/i18n/routing';

export interface PostCardLabels {
  anonymous: string;
  noExcerpt: string;
  draft: string;
  minRead: string;
}

interface PostCardProps {
  post: any;
  image?: ImageMetadata;
  locale: Locale;
  labels: PostCardLabels;
  /**
   * Tag links inside the card. Turned off in the related-posts section of a
   * post page: there the exact tag text must appear only once — in the
   * post's own tag list (a11y-friendly and keeps the e2e contract stable).
   */
  showTags?: boolean;
  lead?: boolean;
}

/**
 * Shared post card for the home page, the blog list and related posts. The
 * whole card is clickable through a stretched link on the title: the anchor
 * covers the card via its ::after pseudo-element, so nested interactive
 * elements stay valid HTML. Tag links sit on top of it with relative
 * positioning + z-index — links inside links are never nested in the DOM.
 */
export async function PostCard({
  post,
  image,
  locale,
  labels,
  showTags = true,
  lead = false,
}: PostCardProps) {
  const { localizedHref } = await getRouting();
  const title = post.fields?.title || post.slug;
  const body = post.fields?.body || post.fields?.content || '';
  const excerpt = post.fields?.excerpt || plainExcerpt(body);
  const tags = parseTags(post.fields?.tags);
  const Heading = lead ? 'h2' : 'h3';

  return (
    <article
      className={`group relative min-w-0 ${lead ? 'grid items-center overflow-hidden rounded-3xl bg-surface-muted md:grid-cols-2' : ''}`}
    >
      <div
        className={
          lead
            ? 'md:h-full md:[&>div]:h-full md:[&_picture]:h-full md:[&_img]:h-full md:[&_.artwork]:h-full'
            : ''
        }
      >
        <Cover
          src={post.fields?.featured_image}
          metadata={image}
          slug={post.slug}
          title={title}
          large={lead}
        />
      </div>
      <div className={lead ? 'p-6 sm:p-8 lg:p-12' : 'pt-5'}>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] font-medium text-muted">
          {post.published_at ? (
            <time dateTime={post.published_at}>{formatDateShort(post.published_at, locale)}</time>
          ) : (
            <span>{labels.draft}</span>
          )}
          <span className="h-3 w-px bg-border-strong" aria-hidden="true" />
          <span className="inline-flex items-center gap-1.5">
            <Clock3 aria-hidden="true" className="size-3.5" />
            {format(labels.minRead, { minutes: readingTimeMinutes(body) })}
          </span>
        </div>
        <Heading
          className={`mt-3 flex items-start justify-between gap-3 font-bold text-balance tracking-[-.035em] ${lead ? 'text-3xl leading-[1.1] lg:text-[2.75rem]' : 'text-[1.375rem] leading-tight'}`}
        >
          <Link
            href={localizedHref(locale, `/blog/${post.slug}`)}
            className="rounded-sm transition-colors after:absolute after:inset-0 group-hover:text-primary"
          >
            {title}
          </Link>
          <ArrowUpRight
            className={`mt-0.5 shrink-0 transition-colors group-hover:text-primary rtl:-rotate-90 ${lead ? 'size-7 text-primary' : 'size-5'}`}
            aria-hidden="true"
          />
        </Heading>
        {excerpt && (
          <p
            className={`mt-3 leading-relaxed text-muted line-clamp-3 ${lead ? 'text-base lg:text-lg' : 'text-[15px]'}`}
          >
            {excerpt}
          </p>
        )}
        {post.fields?.author && <p className="mt-3 text-sm font-medium">{post.fields.author}</p>}
        {showTags && tags.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-1.5">
            {tags.map((tag) => (
              <Link
                key={tag}
                href={{ pathname: localizedHref(locale, '/blog'), query: { tag } }}
                className="tag relative z-10 border border-border"
              >
                {tag}
              </Link>
            ))}
          </div>
        )}
      </div>
    </article>
  );
}
