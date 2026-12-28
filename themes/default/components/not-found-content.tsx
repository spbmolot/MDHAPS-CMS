'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useRouting } from '@/lib/i18n/client-routing';
import { useDictionary } from '@/lib/i18n/use-dictionary';

/**
 * Localized 404 body. Next.js gives not-found pages no access to route
 * params, so the locale comes from the browser path — which the middleware
 * keeps truthful (en has no prefix, every other locale carries its own).
 * The dictionary lazy-loads; English renders immediately as the fallback.
 */
export function NotFoundContent() {
  const { localizedHref, stripLocalePrefix } = useRouting();
  const pathname = usePathname();
  const { locale } = stripLocalePrefix(pathname || '/');
  const dict = useDictionary(locale);

  return (
    <div className="py-12 sm:py-20">
      <div className="mx-auto max-w-2xl px-4 text-center sm:px-6 lg:px-8">
        <p
          className="text-8xl font-bold tracking-[-0.08em] text-primary sm:text-9xl"
          aria-hidden="true"
        >
          404
        </p>
        <h1 className="section-title mt-6">{dict.notFound.title}</h1>
        <p className="mt-3 text-muted">{dict.notFound.text}</p>
        <Link href={localizedHref(locale, '/')} className="button mt-7">
          {dict.notFound.backHome}
        </Link>
      </div>
    </div>
  );
}
