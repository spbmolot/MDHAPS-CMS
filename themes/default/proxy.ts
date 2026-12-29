import { NextRequest, NextResponse } from 'next/server';
import { createServerConfig } from '@mdhaps/sdk/server';
import { readLanguages } from '@/lib/i18n/languages';
import {
  defaultLocale,
  isValidLocale,
  localeChoiceCookie,
  localeNavigationCookie,
  type Locale,
} from '@/lib/i18n/config';

/**
 * Locale prefixing, "as-needed" style:
 *
 * - paths already carrying a valid locale prefix (/ru/blog/…) pass through
 *   untouched and render that locale;
 * - everything else is REWRITTEN — not redirected — to the primary locale, so the
 *   default language keeps clean URLs (/blog/x) while internally rendering
 *   the [locale] segment with the configured language. Query strings survive rewrites;
 * - unknown first segments (/foo/bar) end up under the primary locale as well and 404
 *   inside the locale tree, so no global not-found page is needed.
 *
 * Geo-detection, applied on top of the above: an unprefixed page read
 * (GET/HEAD) by a visitor who never picked a language explicitly (no
 * `locale_choice` cookie) triggers one lookup of the API's geo endpoint.
 * A non-default supported locale answers with a 302 to the prefixed twin
 * of the URL — query string included — so the first visit lands directly
 * on the reader's language. Everything about the lookup is fail-open:
 * no configured absolute API URL, a timeout, a non-200, a malformed or
 * unsupported locale all degrade to the primary locale rewrite, exactly as
 * if detection did not exist. Once the visitor picks a language in the
 * switcher, the cookie disables detection for a year — the choice is final.
 *
 * The matcher excludes /api (revalidation webhooks, the analytics collect
 * endpoint — both must keep working), /uploads (media rewritten to the API
 * in next.config.js), Next.js internals and root-level files — paths whose
 * ONLY segment contains a dot, like /favicon.ico or /robots.txt. The dot
 * test is intentionally anchored to single-segment paths ([^/]*\.[^/]*$):
 * media and build assets already sit under the excluded /uploads and /_next
 * prefixes, so every deeper path — even one with a dot in some segment —
 * still funnels into the locale tree and gets the localized 404 from the
 * [...rest] catch-all instead of the framework's unstyled global one.
 */

// Generous enough for a same-network API hop, small enough that a dead API
// never hurts the first paint. There is deliberately no retry.
const GEO_LOOKUP_TIMEOUT_MS = 800;

/**
 * Absolute API origin for the geo lookup, or null when detection cannot
 * be configured. NEXT_PUBLIC_API_URL is inlined into the middleware bundle
 * at build time; in production deployments behind one domain it is empty
 * or relative, and a relative base is useless for a server-side fetch —
 * so anything that is not absolute http(s) simply disables detection.
 * A trailing slash or a copy-pasted `/api` suffix are tolerated.
 */
function geoApiBase(): string | null {
  // MDHAPS_API_URL wins where it is set (server-side override, same as
  // in next.config.js); either way only an absolute http(s) origin is
  // usable, so each candidate is validated on its own.
  for (const raw of [process.env.MDHAPS_API_URL, process.env.NEXT_PUBLIC_API_URL]) {
    const base = (raw || '')
      .trim()
      .replace(/\/+$/, '')
      .replace(/\/api$/, '');
    if (/^https?:\/\/.+/.test(base)) return base;
  }
  return null;
}

interface GeoLocaleResponse {
  locale?: unknown;
}

/**
 * One shot at the API's geo endpoint. The visitor's accept-language and
 * x-forwarded-for are forwarded as-is — the API cannot see the original
 * client otherwise, it only ever sees the theme server. Any failure —
 * timeout, DNS, non-200, unexpected JSON — resolves to null, never throws.
 */
async function detectLocale(request: NextRequest, apiBase: string): Promise<Locale | null> {
  const headers: Record<string, string> = {};
  const acceptLanguage = request.headers.get('accept-language');
  if (acceptLanguage) headers['accept-language'] = acceptLanguage;
  const forwardedFor = request.headers.get('x-forwarded-for');
  if (forwardedFor) headers['x-forwarded-for'] = forwardedFor;

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), GEO_LOOKUP_TIMEOUT_MS);
  try {
    const response = await fetch(`${apiBase}/api/geo/locale`, {
      method: 'GET',
      headers,
      signal: controller.signal,
      cache: 'no-store',
    });
    if (!response.ok) return null;
    const data = (await response.json()) as GeoLocaleResponse;
    const locale = typeof data?.locale === 'string' ? data.locale : null;
    return locale && isValidLocale(locale) ? locale : null;
  } catch {
    return null;
  } finally {
    clearTimeout(timeout);
  }
}

function previewRewrite(
  request: NextRequest,
  pathname: string,
  primary: Locale
): NextResponse | null {
  if (!request.nextUrl.searchParams.has('preview_token')) return null;

  const segments = pathname.split('/').filter(Boolean);
  const hasLocale = segments.length > 0 && isValidLocale(segments[0]);
  const locale = hasLocale ? segments[0] : primary;
  const rest = hasLocale ? segments.slice(1) : segments;

  let type: 'post' | 'page' | null = null;
  let slug: string | null = null;
  if (rest.length === 2 && rest[0] === 'blog' && rest[1]) {
    type = 'post';
    slug = rest[1];
  } else if (rest.length === 1 && rest[0]) {
    type = 'page';
    slug = rest[0];
  }
  if (!type || !slug) return null;

  const url = request.nextUrl.clone();
  url.pathname = `/${locale}/preview/${type}/${slug}`;
  const response = NextResponse.rewrite(url);
  response.headers.set('Cache-Control', 'private, no-store');
  response.headers.set('Referrer-Policy', 'no-referrer');
  response.headers.set('X-Robots-Tag', 'noindex, nofollow');
  return response;
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const firstSegment = pathname.split('/')[1] || '';

  // Explicit prefixes keep existing bookmarks and preview URLs usable even
  // when a language is no longer in the public menu. The API only overlays
  // active published translations and metadata points back to the source.
  if (isValidLocale(firstSegment)) {
    return previewRewrite(request, pathname, firstSegment) ?? NextResponse.next();
  }
  const { primary, active } = await readLanguages(createServerConfig().apiUrl, defaultLocale);
  const preview = previewRewrite(request, pathname, primary);
  if (preview) return preview;

  const rewriteToDefault = () => {
    const url = request.nextUrl.clone();
    url.pathname = `/${primary}${pathname === '/' ? '' : pathname}`;
    return NextResponse.rewrite(url);
  };

  // Detection is for unprefixed page reads only. Other methods carry
  // bodies or side effects a redirect would break, and the cookie means
  // the visitor already told us — detection never overrides a choice.
  // Next.js data requests (prefetch and client-side navigation payloads)
  // are not page views either: they ask for the content of the URL the
  // visitor is already looking at, so they get the plain rewrite — no
  // lookup, and certainly no redirect.
  const isPageRead =
    (request.method === 'GET' || request.method === 'HEAD') &&
    !request.headers.has('next-router-prefetch') &&
    !request.headers.has('rsc');
  if (
    isPageRead &&
    !request.cookies.has(localeChoiceCookie) &&
    !request.cookies.has(localeNavigationCookie)
  ) {
    const apiBase = geoApiBase();
    if (apiBase) {
      const locale = await detectLocale(request, apiBase);
      if (locale && active.includes(locale) && locale !== primary) {
        const url = request.nextUrl.clone();
        url.pathname = `/${locale}${pathname === '/' ? '' : pathname}`;
        return NextResponse.redirect(url, 302);
      }
    }
  }

  return rewriteToDefault();
}

export const config = {
  matcher: ['/((?!api(?:/|$)|uploads(?:/|$)|_next|[^/]*\\.[^/]*$).*)'],
};
