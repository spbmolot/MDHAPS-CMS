import Link from 'next/link';
import { notFound } from 'next/navigation';

import { ConsultationLink } from '../../ConsultationLink';
import { entry } from '../../api';
import { defaultLocale, isLocale, messages } from '../../i18n';
import { localizedHref } from '../../routes';

export default async function Specialist({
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
  const data = await entry('specialist', params.slug, undefined, locale);
  if (!data) notFound();
  return (
    <article>
      <Link className="back" href={localizedHref('/#services', locale)}>
        <span aria-hidden="true">{locale === 'ar' ? '→' : '←'}</span>{' '}
        {messages[locale ?? defaultLocale].backServices}
      </Link>
      <div className="detail">
        <div>
          <small>{data.fields.role}</small>
          <h1>{data.fields.title}</h1>
          <p>{data.fields.summary}</p>
          <ConsultationLink locale={locale} specialist={data.slug} />
        </div>
        <div className="drawing" aria-hidden="true" />
      </div>
    </article>
  );
}
