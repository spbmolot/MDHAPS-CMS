import Link from 'next/link';
import { notFound } from 'next/navigation';

import {
  chromeProps,
  designCss,
  designProps,
  hiddenOn,
  layers,
  type Viewport,
} from '../../../packages/visual/design';
import { CoverArt } from '../../default/components/art-cover';
import { CommonSection, isCommonSection } from '../../default/components/common-section';
import { ContainerSection } from '../../default/components/container-section';
import type { PageBlocksBlockServiceGrid, PageFields } from '../content';

import { ConsultationLink } from './ConsultationLink';
import { entry, serviceCards, siteLanguages } from './api';
import { defaultLocale, messages, type Locale } from './i18n';
import { localizedHref } from './routes';

type GridTarget = { block: PageBlocksBlockServiceGrid; id: string; visible: Viewport[] };

// Claim each screen once, in document order. The server renders the links
// and headings for every layout, including browsers with JavaScript disabled.
function primarySections<T extends { _design?: unknown }>(blocks: T[]) {
  let remaining: Viewport[] = [...layers];
  const targets = blocks.map((block) => {
    const hidden = hiddenOn(block._design);
    const visible = remaining.filter((device) => !hidden.includes(device));
    remaining = remaining.filter((device) => hidden.includes(device));
    return { block, visible };
  });
  return { targets, remaining };
}

async function ServiceGrid({
  block,
  cards,
  preview,
  id,
  locale,
}: {
  block: PageBlocksBlockServiceGrid;
  cards: ReturnType<typeof serviceCards>;
  preview: boolean;
  id?: string;
  locale?: Locale;
}) {
  const index = await cards;
  const services = (block.services ?? []).map((slug) => index.get(slug));
  return (
    <section className="catalog" data-block="service_grid" {...designProps(block._design)} id={id}>
      <h2>{block.title}</h2>
      <div data-visual-grid="" className="grid">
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

function Interior({
  block,
  locale,
  preview,
  nested = false,
}: {
  block: { _design?: unknown; blocks?: unknown };
  locale?: Locale;
  preview: boolean;
  nested?: boolean;
}) {
  return (
    <ContainerSection
      block={block}
      render={(child) => {
        if (isCommonSection(child.type)) return <CommonSection block={child} studio />;
        if (!nested && child.type === 'container')
          return <Interior block={child} locale={locale} preview={preview} nested />;
        return preview ? (
          <p role="alert">
            {messages[locale ?? defaultLocale].unsupportedBlock} «
            {typeof child.type === 'string' ? child.type : '?'}»
          </p>
        ) : null;
      }}
    />
  );
}

function Section({
  block,
  cards,
  preview,
  services,
  primary,
  locale,
  consultation,
}: {
  consultation: boolean;
  cards: ReturnType<typeof serviceCards>;
  services: GridTarget[];
  primary: Viewport[];
  locale?: Locale;
  block: PageFields['blocks'][number];
  preview: boolean;
}) {
  const kind: string = block.type;
  if (isCommonSection(kind)) return <CommonSection block={block} studio />;
  switch (block.type) {
    case 'container':
      return <Interior block={block} locale={locale} preview={preview} />;
    case 'hero': {
      const hidden = hiddenOn(block._design);
      const secondary = layers.filter(
        (device) => !primary.includes(device) && !hidden.includes(device)
      );
      return (
        <section className="hero" data-block="hero" {...designProps(block._design)}>
          <div>
            <small>{messages[locale ?? defaultLocale].bureau}</small>
            {primary.length > 0 && <h1 {...chromeProps(primary)}>{block.title}</h1>}
            {secondary.length > 0 && <h2 {...chromeProps(secondary)}>{block.title}</h2>}
            <p>{block.text}</p>
            <div className="hero-actions">
              {services.map(
                ({ id, visible }) =>
                  visible.length > 0 && (
                    <a className="action" href={'#' + id} key={id} {...chromeProps(visible)}>
                      {messages[locale ?? defaultLocale].viewServices}{' '}
                      <span aria-hidden="true">↓</span>
                    </a>
                  )
              )}
              {consultation && primary.length > 0 && (
                <ConsultationLink locale={locale} visible={primary} />
              )}
            </div>
          </div>
          <CoverArt design={block._design}>
            <div className="drawing" aria-hidden="true" />
          </CoverArt>
        </section>
      );
    }
    case 'service_grid':
      return (
        <ServiceGrid
          locale={locale}
          block={block}
          cards={cards}
          preview={preview}
          id={services.find((target) => target.block === block)?.id}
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
  const language = locale ?? (await siteLanguages()).primary;
  if (!page) notFound();
  const blocks = page.fields.blocks ?? [];
  const services = primarySections(
    blocks.filter((block) => block.type === 'service_grid')
  ).targets.map((item, i) => ({ ...item, id: i === 0 ? 'services' : 'services-' + (i + 1) }));
  const cards = serviceCards(
    services.flatMap(({ block }) => block.services),
    language
  );
  const heroes = primarySections(blocks.filter((block) => block.type === 'hero'));
  const consultation = !token && slug === 'home';
  return (
    <>
      {blocks.some((block) => block.type === 'container' || '_design' in block) && (
        <style>{designCss}</style>
      )}
      {token && <aside>{messages[language].preview}</aside>}
      {heroes.remaining.length > 0 && (
        <h1 {...chromeProps(heroes.remaining)}>{page.fields.title}</h1>
      )}
      {blocks.map((block, i) => (
        <Section
          locale={language}
          cards={cards}
          services={services}
          key={block._block_id ?? i}
          block={block}
          preview={!!token}
          primary={heroes.targets.find((target) => target.block === block)?.visible ?? []}
          consultation={consultation}
        />
      ))}
      {consultation && heroes.remaining.length > 0 && (
        <ConsultationLink locale={language} visible={heroes.remaining} />
      )}
    </>
  );
}
