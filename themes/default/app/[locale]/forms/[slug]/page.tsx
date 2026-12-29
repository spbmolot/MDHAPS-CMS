import '@mdhaps/forms/form.css';
import { PublicForm } from '@mdhaps/forms/PublicForm';
import { localized, type Prefill } from '@mdhaps/forms/schema';
import { readForm } from '@mdhaps/forms/server';
import { notFound } from 'next/navigation';
import { Illustration } from '@/components/illustration';
import { requireLocale } from '@/lib/i18n/require-locale';

export const dynamic = 'force-dynamic';

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string; slug: string }>;
  searchParams: Promise<Prefill>;
}) {
  const route = await params;
  const locale = requireLocale(route.locale);
  const query = await searchParams;
  const form = await readForm(route.slug, locale, {
    offer: query.offer,
    service: query.service,
    specialist: query.specialist,
  });
  if (!form) notFound();
  const { service, specialist } = query;
  const prefill = { service, specialist };
  const description = localized(form.description, locale);
  return (
    <article className="mf-default shell grid items-start gap-8 py-10 sm:py-14 md:grid-cols-[minmax(0,.85fr)_minmax(0,1.15fr)] lg:gap-16">
      <header className="min-w-0">
        <h1 className="display-title">{localized(form.title, locale)}</h1>
        {description && (
          <p className="mt-4 max-w-md leading-relaxed text-muted sm:text-lg">{description}</p>
        )}
        <Illustration
          name="conversation"
          className="artwork mt-10 hidden max-w-full rounded-2xl md:block"
        />
      </header>
      <PublicForm
        key={JSON.stringify([locale, form.slug, form.version, prefill, query.offer])}
        form={form}
        locale={locale}
        prefill={prefill}
      />
    </article>
  );
}
