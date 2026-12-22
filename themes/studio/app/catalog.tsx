import Link from 'next/link';
import { notFound } from 'next/navigation';

import { designCss, designProps } from '../../../packages/visual/design';
import type { PageBlocksBlockServiceGrid, PageFields } from '../content';

import { ConsultationLink } from './ConsultationLink';
import { entry, serviceCards } from './api';
import { defaultLocale, messages, type Locale } from './i18n';
import { localizedHref } from './routes';

async function ServiceGrid({
  block,
  cards,
  preview,
  first,
  locale,
}: {
  block: PageBlocksBlockServiceGrid & { _design?: unknown };
  cards: ReturnType<typeof serviceCards>;
  preview: boolean;
  first: boolean;
  locale?: Locale;
}) {
  const index = await cards;
  const services = (block.services ?? []).map((slug) => index.get(slug));
  return (
    <section
      className="catalog"
      data-block="service_grid"
      {...designProps(block._design)}
      id={first ? 'services' : undefined}
    >
      <h2>{block.title}</h2>
      <div className="grid">
        {services.map((service, i) =>
          service ? (
            <Link
              href={localizedHref('/services/' + encodeURIComponent(service.slug), locale)}
              className="card"
              key={i}
            >
              <span className="index">
                <span>{String(i + 1).padStart(2, '0')}</span>
                <svg
                  width="78"
                  height="48"
                  viewBox="0 0 78 48"
                  aria-hidden="true"
                  stroke="currentColor"
                  fill="none"
                >
                  <path strokeDasharray="2 2" d="M0 39h78M8 0v48m62-48v48" />
                  <path
                    strokeWidth="1.5"
                    d={
                      [
                        'M8 39V21L29 5l20 16v18m0-18h21L50 5H29M17 39V26h23v13m16 0V27h7v12',
                        'M8 39V11h62v28M8 19h62M16 39V25h23v14m8 0V25h15v14m-37 0V25',
                        'M8 39V9h37v30m0-20h25v20M8 15h37M16 39V21h21v18m15 0V25h11v14m-37 0V21',
                      ][i % 3]
                    }
                  />
                </svg>
                <span className="arrow" aria-hidden="true">
                  ↗
                </span>
              </span>
              <h3>{service.title}</h3>
              <span className="duration">{service.duration}</span>
            </Link>
          ) : preview ? (
            <p role="alert" key={i}>
              {messages[locale ?? defaultLocale].serviceUnavailable} — {block.services[i]}
            </p>
          ) : null
        )}
      </div>
    </section>
  );
}

function Section({
  block,
  cards,
  preview,
  services,
  locale,
  consultation,
}: {
  consultation: boolean;
  cards: ReturnType<typeof serviceCards>;
  services?: PageBlocksBlockServiceGrid;
  locale?: Locale;
  block: PageFields['blocks'][number] & { _design?: unknown };
  preview: boolean;
}) {
  const kind: string = block.type;
  switch (block.type) {
    case 'hero':
      return (
        <section className="hero" data-block="hero" {...designProps(block._design)}>
          <div>
            <small>{messages[locale ?? defaultLocale].bureau}</small>
            <h1>{block.title}</h1>
            <p>{block.text}</p>
            <div className="hero-actions">
              {services && (
                <a className="action" href="#services">
                  {messages[locale ?? defaultLocale].viewServices} <span aria-hidden="true">↓</span>
                </a>
              )}
              {consultation && <ConsultationLink locale={locale} />}
            </div>
          </div>
          <div className="drawing" aria-hidden="true" />
        </section>
      );
    case 'service_grid':
      return (
        <ServiceGrid
          locale={locale}
          block={block}
          cards={cards}
          preview={preview}
          first={block === services}
        />
      );
    default:
      return preview ? (
        <p role="alert">
          {messages[locale ?? defaultLocale].unsupportedBlock} «{kind}»
        </p>
      ) : null;
  }
}

export async function Catalog({
  slug,
  token,
  locale,
}: {
  slug: string;
  token?: string;
  locale?: Locale;
}) {
  const page = await entry('page', slug, token, locale);
  if (!page) notFound();
  const services = page.fields.blocks?.find((block) => block.type === 'service_grid');
  const cards = serviceCards(
    (page.fields.blocks ?? []).flatMap((block) =>
      block.type === 'service_grid' ? block.services : []
    ),
    locale ?? defaultLocale
  );
  const hero = page.fields.blocks?.find((block) => block.type === 'hero');
  const consultation = !token && slug === 'home';
  return (
    <>
      {page.fields.blocks?.some((block) => '_design' in block) && <style>{designCss}</style>}
      {token && <aside>{messages[locale ?? defaultLocale].preview}</aside>}
      {page.fields.blocks?.map((block, i) => (
        <Section
          locale={locale}
          cards={cards}
          services={services}
          key={i}
          block={block}
          preview={!!token}
          consultation={consultation && block === hero}
        />
      ))}
      {consultation && !hero && <ConsultationLink locale={locale} />}
    </>
  );
}
