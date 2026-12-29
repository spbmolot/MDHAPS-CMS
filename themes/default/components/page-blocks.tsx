import 'server-only';
import { CommonSection, isCommonSection } from './common-section';
import { ContainerSection } from './container-section';
import { CoverArt } from '@/components/art-cover';
import { Illustration } from '@/components/illustration';
import { MediaImage } from '@/components/media-image';
import { getImageMetadata, type MediaMap } from '@/lib/media';
import { ArrowRight } from 'lucide-react';
import { sanitizeRichText } from '@/lib/sanitize';

import { chromeProps, designCss, designProps, hiddenOn } from '../../../packages/visual/design';

// The schema is editable and old snapshots can outlive a block definition.
// Interpret only known variants and never spread CMS props onto DOM elements.
type RecordValue = Record<string, unknown>;
const record = (value: unknown): value is RecordValue =>
  !!value && typeof value === 'object' && !Array.isArray(value);
const entries = (value: unknown) => (Array.isArray(value) ? value.filter(record) : []);
const text = (value: unknown) => (typeof value === 'string' ? value.trim() : '');

function safeUrl(value: unknown, image = false) {
  const url = text(value);
  if (!url || url.includes('\\') || /[\r\n\t]/.test(url)) return '';
  if (url.startsWith('/') && !url.startsWith('//')) return url;
  if (!image && /^(#|mailto:|tel:)/i.test(url)) return url;
  if (!/^https?:\/\//i.test(url)) return '';
  try {
    return new URL(url).href;
  } catch {
    return '';
  }
}

function BlockButton({ value }: { value: unknown }) {
  if (!record(value)) return null;
  const href = safeUrl(value.url);
  const label = text(value.label);
  if (!href || !label) return null;
  return (
    <a href={href} className="button">
      {label}
      <ArrowRight aria-hidden="true" className="h-4 w-4 rtl:rotate-180" />
    </a>
  );
}

const heading = 'section-title text-balance';
const description = 'whitespace-pre-line text-base leading-relaxed text-muted sm:text-lg';

function unavailable(block: RecordValue, preview?: string) {
  return preview ? (
    <p role="alert" className="rounded-lg border border-amber-600 p-4">
      ⚠ {preview} — {text(block.type) || '?'}
    </p>
  ) : null;
}

function PageBlock({
  block,
  preview,
  first,
  images,
  depth = 0,
}: {
  block: RecordValue;
  preview?: string;
  first: boolean;
  images: MediaMap;
  depth?: number;
}) {
  if (isCommonSection(block.type)) return <CommonSection block={block} />;
  const title = text(block.title);
  const detail = text(block.text);
  const items = entries(block.items);
  const design = designProps(block._design);
  switch (block.type) {
    case 'container':
      return (
        <ContainerSection
          block={block}
          render={(child) => {
            const supported =
              isCommonSection(child.type) ||
              ['text', 'features', 'gallery', 'cta'].includes(text(child.type)) ||
              (child.type === 'container' && depth === 0);
            return supported ? (
              <PageBlock
                block={child}
                preview={preview}
                first={false}
                images={images}
                depth={depth + 1}
              />
            ) : (
              unavailable(child, preview)
            );
          }}
        />
      );
    case 'hero': {
      const src = safeUrl(block.image, true);
      const Title = first ? 'h1' : 'h2';
      return (
        <section
          data-block="hero"
          {...design}
          className="grid items-center gap-8 border-b border-border pb-10 sm:pb-16 md:grid-cols-2 lg:gap-14"
        >
          <div className="min-w-0 space-y-5">
            {text(block.eyebrow) && <p className="eyebrow">{text(block.eyebrow)}</p>}
            <Title className="display-title">{title}</Title>
            {detail && <p className={description}>{detail}</p>}
            <BlockButton value={block.button} />
          </div>
          {src ? (
            <MediaImage
              metadata={images[src]}
              sizes="(min-width: 1024px) 528px, 100vw"
              priority={first}
              width={1080}
              height={810}
              src={src}
              alt={text(block.alt)}
              className="aspect-[4/3] w-full rounded-3xl object-cover"
            />
          ) : (
            <CoverArt design={block._design}>
              <Illustration name="workshop" className="workshop mx-auto max-w-sm md:max-w-none" />
            </CoverArt>
          )}
        </section>
      );
    }
    case 'features':
      return (
        <section data-block="features" {...design} className="space-y-8">
          {title && <h2 className={heading}>{title}</h2>}
          <ol data-visual-grid="" className="grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item, index) => (
              <li key={index} className="min-w-0 space-y-3 border-t border-border-strong pt-6">
                <span
                  className="mb-2 inline-flex size-11 items-center justify-center rounded-full bg-primary/10 font-mono text-sm font-semibold text-primary"
                  aria-hidden="true"
                >
                  {String(index + 1).padStart(2, '0')}
                </span>
                <h3 className="text-xl font-semibold tracking-tight">{text(item.title)}</h3>
                {text(item.text) && (
                  <p className="whitespace-pre-line leading-7 text-muted">{text(item.text)}</p>
                )}
              </li>
            ))}
          </ol>
        </section>
      );
    case 'text':
      return (
        <section data-block="text" {...design} className="mx-auto max-w-[744px] space-y-5">
          {title && <h2 className={heading}>{title}</h2>}
          <div
            className="prose prose-lg max-w-none"
            dangerouslySetInnerHTML={{ __html: sanitizeRichText(text(block.body)) }}
          />
        </section>
      );
    case 'gallery':
      return (
        <section data-block="gallery" {...design} className="space-y-6">
          {title && <h2 className={heading}>{title}</h2>}
          <div data-visual-grid="" className="grid gap-x-5 gap-y-7 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item, index) => {
              const src = safeUrl(item.image, true);
              if (!src) return null;
              return (
                <figure key={index}>
                  <MediaImage
                    metadata={images[src]}
                    sizes="(min-width: 1024px) 350px, (min-width: 640px) 50vw, 100vw"
                    width={800}
                    height={600}
                    src={src}
                    alt={text(item.alt)}
                    className="aspect-[4/3] w-full rounded-2xl object-cover"
                  />
                  {text(item.caption) && (
                    <figcaption className="mt-3 text-sm text-muted">
                      {text(item.caption)}
                    </figcaption>
                  )}
                </figure>
              );
            })}
          </div>
        </section>
      );
    case 'cta':
      return (
        <section
          data-block="cta"
          {...design}
          className="flex flex-wrap items-center justify-between gap-6 rounded-3xl bg-surface-muted p-6 sm:p-10 lg:p-12"
        >
          <div className="max-w-2xl space-y-3">
            <h2 className={heading}>{title}</h2>
            {detail && <p className={description}>{detail}</p>}
          </div>
          <BlockButton value={block.button} />
        </section>
      );
    default:
      return unavailable(block, preview);
  }
}

// Batch media metadata across sections, including both levels of nested galleries.
function blockImages(blocks: RecordValue[], depth = 0): string[] {
  return blocks.flatMap((block) => {
    if (block.type === 'hero' && depth === 0) return [text(block.image)];
    if (block.type === 'gallery') return entries(block.items).map((item) => text(item.image));
    if (block.type === 'container' && depth < 2)
      return blockImages(entries(block.blocks), depth + 1);
    return [];
  });
}

/** Shared rendering for preview and published pages. A leading hero can own the H1. */
export async function PageBlocks({
  title,
  value,
  standalone,
  preview,
}: {
  preview?: string;
  title: string;
  value: unknown;
  standalone: boolean;
}) {
  const blocks = entries(value);
  if (!blocks.length) return null;
  const fallback = standalone ? hiddenOn(blocks[0]._design) : [];
  const images = await getImageMetadata(blockImages(blocks));
  return (
    <>
      {blocks.some((block) => block.type === 'container' || block._design) && (
        <style>{designCss}</style>
      )}
      <div className={`shell space-y-12 break-words sm:space-y-16 ${standalone ? '' : 'mt-12'}`}>
        {fallback.length > 0 && (
          <h1 className="display-title" {...chromeProps(fallback)}>
            {title}
          </h1>
        )}
        {blocks.map((block, index) => (
          <PageBlock
            preview={preview}
            block={block}
            images={images}
            first={standalone && index === 0}
            key={typeof block._block_id === 'string' ? block._block_id : index}
          />
        ))}
      </div>
    </>
  );
}

export function startsWithHero(value: unknown, body: string) {
  const first = entries(value)[0];
  return first?.type === 'hero' && !!text(first.title) && !body.replace(/<p><\/p>/g, '').trim();
}
