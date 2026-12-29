import '@mdhaps/forms/form.css';
import { PublicForm } from '@mdhaps/forms/PublicForm';
import { localized, type Prefill } from '@mdhaps/forms/schema';
import { readForm } from '@mdhaps/forms/server';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { siteLanguages } from './api';
import { isLocale, messages } from './i18n';
import { localizedHref } from './routes';

export async function FormPage({
  language,
  slug,
  query,
}: {
  language?: string;
  slug: string;
  query: Prefill;
}) {
  language ??= (await siteLanguages()).primary;
  if (!isLocale(language)) notFound();
  const form = await readForm(slug, language, {
    offer: query.offer,
    service: query.service,
    specialist: query.specialist,
  });
  if (!form) notFound();
  const description = localized(form.description, language);
  const prefill = { service: query.service, specialist: query.specialist };
  return (
    <article className="studio-request mf-studio">
      <div className="request-intro">
        <Link className="back" href={localizedHref('/', language)}>
          <span aria-hidden="true">{language === 'ar' ? '→' : '←'}</span> {messages[language].home}
        </Link>
        <h1>{localized(form.title, language)}</h1>
        {description && <p>{description}</p>}
        <div className="drawing plan" aria-hidden="true" />
      </div>
      <PublicForm
        key={JSON.stringify([language, slug, form.version, prefill, query.offer])}
        form={form}
        locale={language}
        prefill={prefill}
      />
    </article>
  );
}
