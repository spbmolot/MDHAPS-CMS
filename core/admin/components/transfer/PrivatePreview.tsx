'use client';

import { createElement, useEffect, useMemo, useState, type ReactNode } from 'react';
import { apiFetch } from '@/lib/api';
import { alertError, badgeMuted, btnSmSecondary, cardClass, checkboxClass } from '@/components/ui';
import { useTools } from './client';
import { Pagination } from './MigrationReport';
import type { Item } from './migration';

type Links = Record<string, string>;
export function staged(url: unknown): url is string {
  return (
    typeof url === 'string' &&
    /^\/api\/transfer\/stage\/[a-f0-9]{32}\/media\/[a-f0-9]{64}$/.test(url)
  );
}

// Share one authenticated download between a draft and its thumbnail. Limit
// reads across all open previews and relinquish the blob with its last reader.
type Picture = { url: string; src?: string; error?: Error };
type Download = {
  readers: Set<(value: Picture) => void>;
  controller: AbortController;
  result?: Picture;
};
const downloads = new Map<string, Download>();
const waiting = new Map<string, Download>();
let loading = 0;

async function fetchImage(url: string, signal: AbortSignal): Promise<Picture> {
  const response = await apiFetch(url, { signal, redirect: 'error' });
  if ([404, 409, 410].includes(response.status)) throw new Error('stage_missing');
  if ([401, 403].includes(response.status)) throw new Error('forbidden');
  if (
    !response.ok ||
    !/^image\/(png|jpeg|gif|webp)$/i.test(response.headers.get('Content-Type')?.split(';')[0] ?? '')
  )
    throw new Error('invalid_media');
  const blob = await response.blob();
  signal.throwIfAborted();
  return { url, src: URL.createObjectURL(blob) };
}

function pump() {
  for (const [url, download] of waiting) {
    if (loading >= 3) return;
    waiting.delete(url);
    loading++;
    void fetchImage(url, download.controller.signal)
      .catch((error: Error): Picture => ({ url, error }))
      .then((result) => {
        if (download.controller.signal.aborted) {
          if (result.src) URL.revokeObjectURL(result.src);
          return;
        }
        download.result = result;
        download.readers.forEach((notify) => notify(result));
      })
      .finally(() => {
        loading--;
        pump();
      });
  }
}

function subscribe(url: string, notify: (value: Picture) => void) {
  if (!staged(url)) return;
  let active = downloads.get(url);
  if (!active) {
    active = { readers: new Set(), controller: new AbortController() };
    downloads.set(url, active);
    waiting.set(url, active);
  }
  const download = active;
  download.readers.add(notify);
  if (download.result) notify(download.result);
  pump();
  return () => {
    download.readers.delete(notify);
    if (download.readers.size) return;
    downloads.delete(url);
    waiting.delete(url);
    download.controller.abort();
    if (download.result?.src) URL.revokeObjectURL(download.result.src);
  };
}

// Never assign remote URLs or the stage URL itself to an image element.
function PrivateImage({ url, alt }: { url: string; alt: string }) {
  const { t, errorMessage } = useTools();
  const [image, setImage] = useState<Picture>();
  useEffect(() => subscribe(url, setImage), [url]);
  if (image?.url !== url) return <span role="status">{t('common.loading')}</span>;
  if (!image.src)
    return (
      <span role="alert" className={alertError}>
        {errorMessage(image.error)}
      </span>
    );
  return (
    // eslint-disable-next-line @next/next/no-img-element -- The image is an authenticated browser blob.
    <img
      src={image.src}
      alt={alt}
      loading="lazy"
      decoding="async"
      className="max-w-full max-h-64 object-contain rounded-lg"
    />
  );
}

const tags = new Set([
  'p',
  'blockquote',
  'pre',
  'code',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'strong',
  'b',
  'em',
  'i',
  'u',
  's',
  'del',
  'ol',
  'ul',
  'li',
  'br',
  'hr',
  'table',
  'thead',
  'tbody',
  'tr',
  'th',
  'td',
  'figure',
  'figcaption',
]);

// An inert template parses the cleaned export without fetching resources.
// Rebuild only formatting nodes. No source attributes, scripts or live links.
function render(body: string, selected: Links) {
  const template = document.createElement('template');
  template.innerHTML = body;
  const approved = new Set(Object.values(selected));
  function visit(parent: Node, depth: number): ReactNode {
    if (depth > 40) return parent.textContent;
    return Array.from(parent.childNodes, (node, key) => {
      if (!(node instanceof Element))
        return node.nodeType === Node.TEXT_NODE ? node.textContent : null;
      const tag = node.localName;
      if (tag === 'img') {
        const url = node.getAttribute('src') ?? '';
        const alt = node.getAttribute('alt') ?? '';
        return staged(url) && approved.has(url) ? (
          <PrivateImage key={key} url={url} alt={alt} />
        ) : (
          alt
        );
      }
      if (tag === 'br' || tag === 'hr') return createElement(tag, { key });
      if (tag === 'a')
        return (
          <span key={key} className="text-primary underline">
            {visit(node, depth + 1)}
          </span>
        );
      return tags.has(tag) ? createElement(tag, { key }, visit(node, depth + 1)) : node.textContent;
    });
  }
  return visit(template.content, 0);
}

export function PrivatePreview({
  fields,
  media,
}: {
  fields: NonNullable<Item['fields']>;
  media: Links;
}) {
  const { t } = useTools();
  const [open, setOpen] = useState(false);
  const content = useMemo(
    () => (open ? render(fields.body, media) : null),
    [open, fields.body, media]
  );
  return (
    <details
      className="mt-2 min-w-0 text-sm open:w-full"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="cursor-pointer text-primary">{t('content.preview')}</summary>
      {open && (
        <article
          data-testid="transfer-preview"
          dir="auto"
          className="prose mt-3 p-4 rounded-xl max-h-[65vh] overflow-auto bg-surface-muted [overflow-wrap:anywhere]"
        >
          <h3>{fields.title}</h3>
          {fields.excerpt && <p>{fields.excerpt}</p>}
          {content}
        </article>
      )}
    </details>
  );
}

export function PhotoSelection({
  catalog,
  selected,
  disabled,
  change,
}: {
  catalog: Links;
  selected: Links;
  disabled: boolean;
  change: (value: Links) => void;
}) {
  const { l, d } = useTools();
  const [open, setOpen] = useState(false);
  const [page, setPage] = useState(0);
  const pageSize = 6;
  const entries = Object.entries(catalog);
  const count = Object.keys(selected).length;
  if (!entries.length) return null;
  return (
    <details
      className={cardClass + ' p-4'}
      data-testid="transfer-photos"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="cursor-pointer font-semibold">
        {d.images}{' '}
        <span className={badgeMuted}>
          {count} / {entries.length}
        </span>
      </summary>
      {open && (
        <div className="space-y-3 mt-3 text-sm">
          <p className="text-muted">{d.exposure}</p>
          <div className="flex gap-2 flex-wrap">
            <button
              className={btnSmSecondary}
              type="button"
              disabled={disabled || count === entries.length}
              onClick={() => change(catalog)}
            >
              {l.select}
            </button>
            <button
              className={btnSmSecondary}
              type="button"
              disabled={disabled || !count}
              onClick={() => change({})}
            >
              {l.clear}
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-2 max-h-[60vh] overflow-auto">
            {entries.slice(page * pageSize, (page + 1) * pageSize).map(([source, url]) => (
              <label
                key={source}
                className="min-w-0 cursor-pointer grid gap-2 content-start p-3 rounded-xl border border-border has-[:checked]:border-primary"
              >
                <span className="flex gap-2 items-start text-xs">
                  <input
                    type="checkbox"
                    className={checkboxClass + ' shrink-0'}
                    disabled={disabled}
                    checked={!!selected[source]}
                    onChange={(event) => {
                      const next = { ...selected };
                      if (event.target.checked) next[source] = url;
                      else delete next[source];
                      change(next);
                    }}
                  />
                  <bdi dir="ltr">{source}</bdi>
                </span>
                {selected[source] === url && <PrivateImage url={url} alt="" />}
              </label>
            ))}
          </div>
          <Pagination page={page} count={Math.ceil(entries.length / pageSize)} change={setPage} />
        </div>
      )}
    </details>
  );
}
