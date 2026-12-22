import { notFound } from 'next/navigation';

/**
 * Catch-all for unmatched paths beneath a locale: /ru/no-such-thing and
 * deeper variants land here and become a proper localized 404 (rendered by
 * the segment's not-found.tsx inside the localized layout). Without this
 * page an unknown URL falls through to the framework's unstyled global 404,
 * because Next.js cannot tell which segment owns a path no page claims.
 */
export default function CatchAllPage() {
  notFound();
}
