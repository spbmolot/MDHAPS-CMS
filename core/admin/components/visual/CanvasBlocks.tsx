'use client';

import { useEffect, useState } from 'react';
import { ArrowRight, ImageIcon } from 'lucide-react';
import { API_URL, apiFetch } from '@/lib/api';
import { isObject, type FieldValues } from '@/lib/fieldValues';
import { chromeProps, designProps, type Viewport } from '../../../../packages/visual/design';
import {
  CommonSection,
  isCommonSection,
} from '../../../../themes/default/components/common-section';
import { CoverArt } from '../../../../themes/default/components/art-cover';
import { Illustration } from '../../../../themes/default/components/illustration';
import { defaultLocale, isLocale, messages } from '../../../../themes/studio/app/i18n';
import { CanvasRichText, Inline, imageUrl, text } from './CanvasFields';
import styles from './Canvas.module.css';

type Service = { title: string; duration: string };

// The public theme hides buttons with unusable links. While editing, keep
// their labels reachable even before the editor has set a destination.
function visibleButton(button: FieldValues) {
  const url = text(button.url).trim();
  if (!text(button.label).trim() || /[\\\r\n\t]/.test(url)) return false;
  return /^(#|mailto:|tel:)/i.test(url) || !!imageUrl(url);
}

// Only use published related entries, even when the editor can access drafts.
// One paginated read per language, shared between all service grids.
export function useServices(blocks: FieldValues[], locale?: string) {
  const [services, setServices] = useState<Map<string, Service>>(new Map());
  const wanted = blocks
    .flatMap((block) =>
      block.type === 'service_grid' && Array.isArray(block.services)
        ? block.services.filter((slug) => typeof slug === 'string' && /^[a-z0-9-]+$/.test(slug))
        : []
    )
    .sort()
    .join(',');
  useEffect(() => {
    if (!wanted) return;
    const controller = new AbortController();
    async function load() {
      const found = new Map<string, Service>();
      const missing = new Set(wanted.split(','));
      const query = new URLSearchParams({ status: 'published', limit: '100' });
      if (isLocale(locale)) query.set('locale', locale);
      let page = 1;
      while (!controller.signal.aborted) {
        const response = await apiFetch('/api/content/service?' + query + '&page=' + page, {
          signal: controller.signal,
        });
        if (!response.ok) break;
        const result = await response.json();
        for (const row of result.items) {
          if (!missing.delete(row.slug)) continue;
          found.set(row.slug, {
            title: text(row.fields.title),
            duration: text(row.fields.duration),
          });
        }
        if (
          !missing.size ||
          !Number.isInteger(result.pages) ||
          page >= result.pages ||
          !result.items.length
        )
          break;
        page++;
      }
      if (!controller.signal.aborted) setServices(found);
    }
    setServices(new Map());
    void load().catch(() => {
      /* A missing service is identified by its slug in the editor. */
    });
    return () => controller.abort();
  }, [wanted, locale]);
  return services;
}

function ServiceCard({ index, service }: { index: number; service: Service }) {
  return (
    <div className={styles.service + ' card'}>
      <div className={styles.index}>
        <span>{String(index + 1).padStart(2, '0')}</span>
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
              ][index % 3]
            }
          />
        </svg>
        <span className={styles.arrow} aria-hidden="true">
          ↗
        </span>
      </div>
      <h3>{service.title}</h3>
      <span className="duration">{service.duration}</span>
    </div>
  );
}

type BlockProps = {
  block: FieldValues;
  first: boolean;
  studio: boolean;
  locale?: string;
  label: string;
  unsupported: string;
  services: Map<string, Service>;
  serviceDevices: Viewport[];
  change?: (next: FieldValues, path: string) => void;
};

export function CanvasBlock({
  block,
  first,
  studio,
  locale,
  label,
  unsupported,
  services,
  serviceDevices,
  change,
}: BlockProps) {
  const visual = {
    'data-block': String(block.type),
    'data-visual-block': '',
    ...designProps(block._design, API_URL),
  };
  const items: unknown[] = Array.isArray(block.items) ? block.items : [];
  function field(key: string, index?: number) {
    const row = index === undefined ? block : items[index];
    if (!isObject(row)) return null;
    const value = text(row[key]);
    if (key !== 'title' && !value && (!change || !(key in row))) return null;
    const path = index === undefined ? key : 'items.' + index + '.' + key;
    const edit = (next: string) => {
      const updated = { ...row, [key]: next };
      change?.(
        index === undefined
          ? updated
          : {
              ...block,
              items: items.map((item, i) => (i === index ? updated : item)),
            },
        path
      );
    };
    return <Inline path={path} label={label} value={value} change={change && edit} />;
  }
  if (isCommonSection(block.type)) {
    return (
      <CommonSection block={block} studio={studio} uploadBase={API_URL} edit={change && field} />
    );
  }
  const detail = field('text');
  const title = field('title');
  const button = isObject(block.button) ? block.button : null;
  const action =
    button && (change || visibleButton(button)) ? (
      <span className={styles.button}>
        <Inline
          label={label}
          path="button.label"
          value={text(button.label)}
          change={
            change &&
            ((value) => change({ ...block, button: { ...button, label: value } }, 'button.label'))
          }
        />
        <ArrowRight size={16} aria-hidden />
      </span>
    ) : null;
  const sectionTitle = text(block.title) || (change && 'title' in block) ? <h2>{title}</h2> : null;
  const warning = (
    <div className={styles.warning}>
      {unsupported} · {text(block.type)}
    </div>
  );
  if (studio) {
    const t = messages[isLocale(locale) ? locale : defaultLocale];
    const Title = first ? 'h1' : 'h2';
    if (block.type === 'hero')
      return (
        <section className={styles.studioHero} {...visual}>
          <div>
            <small>{t.bureau}</small>
            <Title>{title}</Title>
            {detail && <p>{detail}</p>}
            {serviceDevices.length > 0 && (
              <span className={styles.action} {...chromeProps(serviceDevices)}>
                {t.viewServices}
                <span aria-hidden>↓</span>
              </span>
            )}
          </div>
          <CoverArt design={block._design}>
            <div aria-hidden className={styles.drawing} />
          </CoverArt>
        </section>
      );
    if (block.type === 'service_grid')
      return (
        <section {...visual}>
          <h2>{title}</h2>
          <div data-visual-grid="" className={styles.catalog}>
            {Array.isArray(block.services) &&
              block.services.map((slug, index) => {
                const service = services.get(slug);
                return service ? (
                  <ServiceCard key={index} index={index} service={service} />
                ) : (
                  <div className={styles.warning} key={index}>
                    {t.serviceUnavailable} · {text(slug)}
                  </div>
                );
              })}
          </div>
        </section>
      );
    return warning;
  }

  switch (block.type) {
    case 'hero': {
      const src = imageUrl(block.image);
      const eyebrow = field('eyebrow');
      const Title = first ? 'h1' : 'h2';
      return (
        <section className={styles.hero} {...visual}>
          <div className={styles.lead}>
            {eyebrow && <p className={styles.eyebrow + ' eyebrow'}>{eyebrow}</p>}
            <Title className={styles.display}>{title}</Title>
            {detail && <p className={styles.detail}>{detail}</p>}
            {action}
          </div>
          {src ? (
            <img src={src} alt={text(block.alt)} draggable={false} referrerPolicy="no-referrer" />
          ) : (
            <CoverArt design={block._design}>
              <Illustration name="workshop" className={styles.workshop} />
            </CoverArt>
          )}
        </section>
      );
    }
    case 'cta':
      return (
        <section className={styles.cta} {...visual}>
          <div>
            <h2>{title}</h2>
            {detail && <p className={styles.detail}>{detail}</p>}
          </div>
          {action}
        </section>
      );
    case 'text':
      return (
        <section className={styles.column} {...visual}>
          {sectionTitle}
          <CanvasRichText
            label={label}
            path="body"
            value={text(block.body)}
            change={change && ((body) => change({ ...block, body }, 'body'))}
          />
        </section>
      );
    case 'features':
    case 'gallery':
      return (
        <section {...visual}>
          {sectionTitle}
          <div data-visual-grid="" className={styles.cards}>
            {items.map((item, i) => {
              if (!isObject(item)) return null;
              if (block.type === 'features') {
                const description = field('text', i);
                return (
                  <div className={styles.feature} key={i}>
                    <span aria-hidden>{String(i + 1).padStart(2, '0')}</span>
                    <h3>{field('title', i)}</h3>
                    {description && <p>{description}</p>}
                  </div>
                );
              }
              const src = imageUrl(item.image);
              const caption = field('caption', i);
              return src || change ? (
                <figure key={i}>
                  {src ? (
                    <img
                      src={src}
                      alt={text(item.alt)}
                      draggable={false}
                      referrerPolicy="no-referrer"
                    />
                  ) : (
                    <div className={styles.missing}>
                      <ImageIcon size={32} aria-hidden />
                    </div>
                  )}
                  {caption && <figcaption>{caption}</figcaption>}
                </figure>
              ) : null;
            })}
          </div>
        </section>
      );
    default:
      return warning;
  }
}
