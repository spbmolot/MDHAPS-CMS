'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { AlertTriangle } from 'lucide-react';
import { useRouting } from '@/lib/i18n/client-routing';
import { useDictionary } from '@/lib/i18n/use-dictionary';

/**
 * Locale-tree error boundary: catches render-time failures anywhere below
 * the layout (the header and footer stay in place). "Try again" re-renders
 * the segment — enough when the API hiccupped or the network dropped.
 *
 * Error boundaries receive no route params and must be client components,
 * so the locale is read from the browser path, exactly like the 404 page.
 */
export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const { localizedHref, stripLocalePrefix } = useRouting();
  const pathname = usePathname();
  const { locale } = stripLocalePrefix(pathname || '/');
  const dict = useDictionary(locale);

  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="py-20 sm:py-28">
      <div className="mx-auto max-w-xl px-4 text-center sm:px-6 lg:px-8">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-xl border border-danger/30 bg-danger/10">
          <AlertTriangle className="h-7 w-7 text-danger" aria-hidden="true" />
        </div>
        <h1 className="section-title mt-6">{dict.error.title}</h1>
        <p className="mt-3 text-muted">{dict.error.text}</p>
        {error.digest && (
          <p className="mt-2 text-xs text-muted">
            {dict.error.reference} {error.digest}
          </p>
        )}
        <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
          <button type="button" onClick={reset} className="button w-full sm:w-auto">
            {dict.error.tryAgain}
          </button>
          <Link href={localizedHref(locale, '/')} className="text-link px-3 py-2">
            {dict.error.goHome}
          </Link>
        </div>
      </div>
    </div>
  );
}
