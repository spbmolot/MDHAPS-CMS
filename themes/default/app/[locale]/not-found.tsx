import { NotFoundContent } from '@/components/not-found-content';

/**
 * 404 inside the locale tree: missing posts, unknown paths beneath a locale
 * prefix, anything the middleware rewrites into /en/… that matches nothing.
 * The layout (header/footer, html lang) is already localized; the content
 * itself is a client component because Next.js passes no params to
 * not-found pages — the locale is read from the browser path instead.
 */
export default function NotFound() {
  return <NotFoundContent />;
}
