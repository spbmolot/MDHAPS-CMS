import { NextResponse, type NextRequest } from 'next/server';

import { defaultLocale } from './app/i18n';
import { routeLocale } from './app/routes';

// The root layout has no access to nested page params or the detail query.
// Supply the language for the first HTML response, including direct RTL links.
export function proxy(request: NextRequest) {
  const { pathname, searchParams } = request.nextUrl;
  const headers = new Headers(request.headers);
  headers.set('x-studio-locale', routeLocale(pathname, searchParams.get('lang')) ?? defaultLocale);
  return NextResponse.next({ request: { headers } });
}

export const config = {
  matcher: ['/((?!api/|_next/|uploads/|[^/]*\\.[^/]*$).*)'],
};
