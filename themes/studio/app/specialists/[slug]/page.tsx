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
  return pageMetadata('specialist', slug, isLocale(code) ? code : undefined, preview_token);
}

export default async function Specialist({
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
  const data = await entry('specialist', params.slug, token, locale);
  if (!data) notFound();
  const language = locale ?? (await siteLanguages()).primary;
  return (
    <article>
      {token && <aside>{messages[language].preview}</aside>}
      <Link className="back" href={localizedHref('/#services', locale)}>
        <span aria-hidden="true">{language === 'ar' ? '→' : '←'}</span>{' '}
        {messages[language].backServices}
      </Link>
      <div className="detail">
        <div>
          <small>{data.fields.role}</small>
          <h1>{data.fields.title}</h1>
          <p>{data.fields.summary}</p>
          {!token && <ConsultationLink locale={language} specialist={data.slug} />}
        </div>
        <div className="drawing" aria-hidden="true" />
      </div>
    </article>
  );
}
