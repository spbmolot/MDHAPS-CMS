import { NextResponse, type NextRequest } from 'next/server';

import { routeLocale } from './app/routes';

// The root layout has no access to nested page params or the detail query.
// Supply the language for the first HTML response, including direct RTL links.
export function proxy(request: NextRequest) {
  const { pathname, searchParams } = request.nextUrl;
  const headers = new Headers(request.headers);
  headers.set('x-studio-locale', routeLocale(pathname, searchParams.get('lang')) ?? '');
  const response = NextResponse.next({ request: { headers } });
  if (searchParams.has('preview_token')) {
    response.headers.set('Cache-Control', 'private, no-store');
    response.headers.set('Referrer-Policy', 'no-referrer');
    response.headers.set('X-Robots-Tag', 'noindex, nofollow');
  }
  return response;
}

export const config = {
  matcher: ['/((?!api/|_next/|uploads/|[^/]*\\.[^/]*$).*)'],
};
