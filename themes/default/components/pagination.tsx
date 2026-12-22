import Link from 'next/link';
import type { UrlObject } from 'url';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { format } from '@/lib/i18n/format';

export interface PaginationLabels {
  ariaLabel: string;
  pageOf: string;
  previous: string;
  next: string;
  prevAria: string;
  nextAria: string;
  pageAria: string;
  pageCurrentAria: string;
}

interface PaginationProps {
  /** Current page, 1-based */
  page: number;
  /** Total number of pages */
  pages: number;
  /** Builds the href for a page number, preserving any active filters */
  makeHref: (page: number) => UrlObject;
  labels: PaginationLabels;
}

type PageItem = number | 'ellipsis';

/**
 * Page numbers to show: everything when there are at most 7 pages,
 * otherwise the first/last page and a window around the current one,
 * with ellipses in between.
 */
function pageItems(page: number, pages: number): PageItem[] {
  if (pages <= 7) {
    return Array.from({ length: pages }, (_, i) => i + 1);
  }
  const items: PageItem[] = [1];
  const start = Math.max(2, page - 1);
  const end = Math.min(pages - 1, page + 1);
  if (start > 2) items.push('ellipsis');
  for (let i = start; i <= end; i++) items.push(i);
  if (end < pages - 1) items.push('ellipsis');
  items.push(pages);
  return items;
}

const linkClass =
  'inline-flex h-9 min-w-9 items-center justify-center rounded-full border border-border bg-surface px-2.5 text-sm font-medium text-foreground shadow-card transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';

const disabledClass =
  'inline-flex h-9 min-w-9 items-center justify-center rounded-full border border-border px-2.5 text-sm font-medium text-muted opacity-50';

/**
 * Server-rendered pagination: the state lives in the URL, so every page is
 * shareable. Renders nothing for a single page.
 */
export function Pagination({ page, pages, makeHref, labels }: PaginationProps) {
  if (pages <= 1) return null;

  const items = pageItems(page, pages);

  return (
    <nav aria-label={labels.ariaLabel} className="mt-12">
      <p className="text-center text-sm text-muted">{format(labels.pageOf, { page, pages })}</p>
      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
        {page > 1 ? (
          <Link href={makeHref(page - 1)} aria-label={labels.prevAria} className={linkClass}>
            <ChevronLeft className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />
            <span className="ms-1 hidden sm:inline">{labels.previous}</span>
          </Link>
        ) : (
          <span aria-disabled="true" className={disabledClass}>
            <ChevronLeft className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />
            <span className="ms-1 hidden sm:inline">{labels.previous}</span>
          </span>
        )}

        {items.map((item, index) =>
          item === 'ellipsis' ? (
            <span
              key={`ellipsis-${index}`}
              aria-hidden="true"
              className="inline-flex h-9 min-w-9 items-center justify-center text-sm text-muted"
            >
              …
            </span>
          ) : item === page ? (
            <Link
              key={item}
              href={makeHref(item)}
              aria-current="page"
              aria-label={format(labels.pageCurrentAria, { page: item })}
              className="inline-flex h-9 min-w-9 items-center justify-center rounded-full bg-primary px-2.5 text-sm font-medium text-primary-fg shadow-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {item}
            </Link>
          ) : (
            <Link
              key={item}
              href={makeHref(item)}
              aria-label={format(labels.pageAria, { page: item })}
              className={linkClass}
            >
              {item}
            </Link>
          )
        )}

        {page < pages ? (
          <Link href={makeHref(page + 1)} aria-label={labels.nextAria} className={linkClass}>
            <span className="me-1 hidden sm:inline">{labels.next}</span>
            <ChevronRight className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />
          </Link>
        ) : (
          <span aria-disabled="true" className={disabledClass}>
            <span className="me-1 hidden sm:inline">{labels.next}</span>
            <ChevronRight className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />
          </span>
        )}
      </div>
    </nav>
  );
}
