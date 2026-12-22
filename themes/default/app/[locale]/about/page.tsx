import type { Metadata } from 'next';
import Link from 'next/link';
import { Illustration } from '@/components/illustration';
import { getDictionary } from '@/lib/i18n/get-dictionary';
import { localeAlternates, localizedHref } from '@/lib/i18n/config';
import { localeOrDefault, requireLocale } from '@/lib/i18n/require-locale';

interface PageProps {
  params: Promise<{ locale: string }>;
}

export async function generateMetadata({ params: route }: PageProps): Promise<Metadata> {
  const params = await route;
  const locale = localeOrDefault(params.locale);
  const dict = await getDictionary(locale);
  return {
    title: dict.about.metaTitle,
    description: dict.about.metaDescription,
    alternates: {
      canonical: localizedHref(locale, '/about'),
      languages: localeAlternates('/about'),
    },
  };
}

export default async function AboutPage({ params: route }: PageProps) {
  const params = await route;
  const locale = requireLocale(params.locale);
  const dict = await getDictionary(locale);

  return (
    <article className="shell grid items-start gap-8 py-10 sm:py-14 md:grid-cols-[.85fr_1.15fr] lg:gap-20">
      <header>
        <h1 className="display-title">{dict.about.title}</h1>
        <p className="mt-4 max-w-sm leading-relaxed text-muted sm:text-lg">{dict.about.subtitle}</p>
        <Illustration
          name="workshop"
          className="workshop mx-auto mt-6 max-w-xs md:mt-10 md:max-w-full"
        />
      </header>
      <div className="prose min-w-0 sm:prose-lg">
        <p>
          {dict.about.introPre}
          <strong>{dict.about.introBrand}</strong>
          {dict.about.introPost}
        </p>
        <h2>{dict.about.findTitle}</h2>
        <p>
          {dict.about.findPre}
          <Link href={localizedHref(locale, '/blog')}>{dict.about.findLink}</Link>
          {dict.about.findPost}
        </p>
        <h2>{dict.about.techTitle}</h2>
        <ul>
          <li>{dict.about.tech1}</li>
          <li>{dict.about.tech2}</li>
          <li>{dict.about.tech3}</li>
        </ul>
        <p className="rounded-2xl bg-surface-muted p-5 text-sm leading-relaxed text-muted">
          {dict.about.outroPre} <code className="break-all">{dict.about.outroFile.trim()}</code>{' '}
          {dict.about.outroPost}
        </p>
      </div>
    </article>
  );
}
