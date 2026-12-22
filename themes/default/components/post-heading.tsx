import { Clock3 } from 'lucide-react';
import type { ImageMetadata } from '@mdhaps/sdk';
import type { Locale } from '@/lib/i18n/config';
import { formatDateLong, readingTimeMinutes } from '@/lib/posts';
import { format } from '@/lib/i18n/format';
import { Cover } from './cover';

interface PostHeadingProps {
  title: string;
  slug: string;
  body: string;
  excerpt?: string;
  author?: string;
  published?: string | null;
  locale: Locale;
  minRead: string;
  src?: string;
  image?: ImageMetadata;
}

/** Use the same crop, headline and byline in draft previews and on published posts. */
export function PostHeading({
  title,
  slug,
  body,
  author,
  published,
  locale,
  minRead,
  src,
  image,
  excerpt,
}: PostHeadingProps) {
  return (
    <header className="shell mb-10 grid items-center gap-7 border-b border-border pb-10 md:grid-cols-[1.12fr_1fr] md:gap-12 lg:pb-14">
      <div className="min-w-0">
        <h1 className="display-title">{title}</h1>
        {excerpt && (
          <p className="mt-5 text-pretty text-lg leading-relaxed text-muted">{excerpt}</p>
        )}
        <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted">
          {author && <span className="font-semibold text-foreground">{author}</span>}
          {published && <time dateTime={published}>{formatDateLong(published, locale)}</time>}
          <span className="inline-flex items-center gap-1.5">
            <Clock3 className="size-4" aria-hidden="true" />
            {format(minRead, { minutes: readingTimeMinutes(body) })}
          </span>
        </div>
      </div>
      <Cover title={title} slug={slug} src={src} metadata={image} large />
    </header>
  );
}
