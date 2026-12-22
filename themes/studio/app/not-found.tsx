'use client';

import Link from 'next/link';

import { useRouteLocale } from './StudioFrame';
import { defaultLocale, messages } from './i18n';
import { localizedHref } from './routes';

export default function NotFound() {
  const locale = useRouteLocale();
  const labels = messages[locale ?? defaultLocale];
  return (
    <article id="studio-not-found" className="detail">
      <div>
        <small>404</small>
        <h1>{labels.notFound}</h1>
        <Link className="action" href={localizedHref('/', locale)}>
          {labels.home}{' '}
          <span className="forward" aria-hidden="true">
            ↗
          </span>
        </Link>
      </div>
      <div className="drawing plan" aria-hidden="true" />
    </article>
  );
}
