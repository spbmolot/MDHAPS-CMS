import { copy } from '@mdhaps/forms/copy';
import { readForm } from '@mdhaps/forms/server';
import Link from 'next/link';
import { cache } from 'react';

import { chromeProps, type Viewport } from '../../../packages/visual/design';

import { defaultLocale, type Locale } from './i18n';
import { localizedHref } from './routes';

// Multiple placements on one responsive page still need a single API lookup.
const consultation = cache((locale: Locale, service: string) =>
  readForm('consultation', locale, { linkService: service }).catch(() => null)
);

// Consultation is opt-in. A disabled form or an older/unavailable forms API
// must never cause a published service, profile or catalog to disappear.
export async function ConsultationLink({
  locale = defaultLocale,
  service,
  shown,
  specialist,
  visible,
}: {
  locale?: Locale;
  service?: string;
  shown?: { id: string; version: number; title: string; duration?: string };
  specialist?: string;
  visible?: Viewport[];
}) {
  const form = await consultation(locale, service ?? '');
  if (!form) return null;
  const params = new URLSearchParams();
  if (service) {
    params.set('service', service);
    const offer = form.fields
      .find((field) => field.type === 'service')
      ?.options.find((item) => item.value === service)?.offer;
    // Another editor could publish between rendering the service and reading the form.
    // A mismatched offer would attribute a duration the visitor never saw.
    if (
      offer &&
      shown &&
      offer.content_id === shown.id &&
      offer.version === shown.version &&
      offer.title === shown.title &&
      offer.duration === (shown.duration ?? '')
    )
      params.set('offer', offer.token);
  }
  if (specialist) params.set('specialist', specialist);
  const href = localizedHref('/forms/consultation', locale) + (params.size ? '?' + params : '');
  return (
    <Link
      href={href}
      {...(visible && chromeProps(visible))}
      prefetch={false}
      className="action consultation"
      data-testid="studio-consultation"
    >
      {copy[locale].consultation}
      <span aria-hidden="true" className="forward">
        ↗
      </span>
    </Link>
  );
}
