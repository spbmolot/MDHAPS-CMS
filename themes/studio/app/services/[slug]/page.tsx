import Link from 'next/link';
import { notFound } from 'next/navigation';

import { ConsultationLink } from '../../ConsultationLink';
import { entry } from '../../api';
import { defaultLocale, isLocale, messages } from '../../i18n';
import { localizedHref } from '../../routes';

export default async function Service({
  params: route,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ lang?: string | string[] }>;
}) {
  const params = await route;
  const query = await searchParams;
  const lang = Array.isArray(query.lang) ? query.lang[0] : query.lang;
  const locale = isLocale(lang) ? lang : undefined;
  const data = await entry('service', params.slug, undefined, locale);
  if (!data) notFound();
  const specialist = await entry('specialist', data.fields.specialist, undefined, locale);
  return (
    <article>
      <Link className="back" href={localizedHref('/#services', locale)}>
        <span aria-hidden="true">{locale === 'ar' ? '→' : '←'}</span>{' '}
        {messages[locale ?? defaultLocale].backServices}
      </Link>
      <div className="detail">
        <div>
          <small>{data.fields.duration}</small>
          <h1>{data.fields.title}</h1>
          <p>{data.fields.summary}</p>
          <ConsultationLink
            locale={locale}
            service={data.slug}
            specialist={specialist?.slug}
            shown={{
              id: data.id,
              version: data.version,
              title: data.fields.title,
              duration: data.fields.duration,
            }}
          />
          {specialist && (
            <Link
              className="person"
              href={localizedHref('/specialists/' + encodeURIComponent(specialist.slug), locale)}
            >
              <span>{specialist.fields.role}</span>
              <strong>{specialist.fields.title}</strong>
              <span className="arrow" aria-hidden="true">
                ↗
              </span>
            </Link>
          )}
        </div>
        <div className="drawing plan" aria-hidden="true" />
      </div>
    </article>
  );
}
