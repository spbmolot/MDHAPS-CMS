import Link from 'next/link';
import { notFound } from 'next/navigation';

import { ConsultationLink } from '../../ConsultationLink';
import { entry, siteLanguages } from '../../api';
import { isLocale, messages } from '../../i18n';
import { pageMetadata } from '../../metadata';
import { localizedHref } from '../../routes';

export async function generateMetadata({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ lang?: string | string[]; preview_token?: string }>;
}) {
  const { slug } = await params;
  const { lang, preview_token } = await searchParams;
  const code = Array.isArray(lang) ? lang[0] : lang;
  return pageMetadata('service', slug, isLocale(code) ? code : undefined, preview_token);
}

export default async function Service({
  params: route,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ lang?: string | string[]; preview_token?: string }>;
}) {
  const params = await route;
  const query = await searchParams;
  const token = query.preview_token;
  const lang = Array.isArray(query.lang) ? query.lang[0] : query.lang;
  const locale = isLocale(lang) ? lang : undefined;
  const data = await entry('service', params.slug, token, locale);
  if (!data) notFound();
  const language = locale ?? (await siteLanguages()).primary;
  const specialist = await entry('specialist', data.fields.specialist, undefined, locale);
  return (
    <article>
      {token && <aside>{messages[language].preview}</aside>}
      <Link className="back" href={localizedHref('/#services', locale)}>
        <span aria-hidden="true">{language === 'ar' ? '→' : '←'}</span>{' '}
        {messages[language].backServices}
      </Link>
      <div className="detail">
        <div>
          <small>{data.fields.duration}</small>
          <h1>{data.fields.title}</h1>
          <p>{data.fields.summary}</p>
          {!token && (
            <ConsultationLink
              locale={language}
              service={data.slug}
              specialist={specialist?.slug}
              shown={{
                id: data.id,
                version: data.version,
                title: data.fields.title,
                duration: data.fields.duration,
              }}
            />
          )}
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
