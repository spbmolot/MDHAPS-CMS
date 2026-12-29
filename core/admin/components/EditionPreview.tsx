'use client';

import { Columns2, ExternalLink, Eye, Monitor, Smartphone, Tablet, X } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';
import { apiFetch } from '@/lib/api';
import type { Draft } from '@/lib/editorialDraft';
import { useI18n } from '@/lib/i18n';
import { buildPreviewUrl, usePreviewRoute } from '@/lib/preview';
import { alertError, btnSecondary, btnSmSuccess, btnSmSecondary } from './ui';
import { editionPreviewLabels } from './editionPreviewLabels';

type Part = Pick<Draft, 'fields'> & Partial<Pick<Draft, 'meta'>>;
type Props = {
  kind: string;
  slug: string;
  language: string;
  endpoint: string;
  disabled: boolean;
  published: boolean;
  live: Draft;
  draft: Draft;
  currentTranslation?: Part;
  draftTranslation?: Part;
  fields: { name: string; label: string }[];
};
type Change = { path: string; before: unknown; after: unknown };
const sizes = [
  ['desktop', 1280, Monitor],
  ['tablet', 768, Tablet],
  ['phone', 390, Smartphone],
] as const;

function changes(props: Props) {
  const list: Change[] = [];
  function visit(path: string, before: unknown, after: unknown) {
    if (before === after || list.length > 100) return;
    if (
      before &&
      after &&
      typeof before === 'object' &&
      typeof after === 'object' &&
      Array.isArray(before) === Array.isArray(after)
    ) {
      const a = before as Record<string, unknown>,
        b = after as Record<string, unknown>;
      for (const key of new Set([...Object.keys(a), ...Object.keys(b)])) {
        if (list.length > 100) break;
        if (key !== '_block_id')
          visit(
            path + (Array.isArray(before) ? ' [' + (Number(key) + 1) + ']' : ' · ' + key),
            a[key],
            b[key]
          );
      }
    } else list.push({ path, before, after });
  }
  function compare(prefix: string, a: Part | undefined, b: Part) {
    const fields = a?.fields || {};
    for (const key of new Set([...Object.keys(fields), ...Object.keys(b.fields)])) {
      visit(
        prefix + (props.fields.find((field) => field.name === key)?.label || key),
        fields[key],
        b.fields[key]
      );
    }
    visit(prefix + 'SEO', a?.meta ?? {}, b.meta ?? {});
  }
  compare('', props.published ? props.live : undefined, props.draft);
  if (props.draftTranslation)
    compare(
      props.language + ' · ',
      props.published ? props.currentTranslation : undefined,
      props.draftTranslation
    );
  return list;
}

function value(data: unknown) {
  if (data === null || data === undefined) return '—';
  if (typeof data === 'string') return data || '“”';
  return JSON.stringify(data, (key, item) => (key === '_block_id' ? undefined : item), 2);
}

function PageFrame({ title, href, width }: { title: string; href: string | null; width: number }) {
  const { locale } = useI18n();
  const l = editionPreviewLabels[locale];
  const box = useRef<HTMLDivElement>(null);
  const [available, setAvailable] = useState(0);
  useEffect(() => {
    const node = box.current;
    if (!node) return;
    const observer = new ResizeObserver(([entry]) => setAvailable(entry.contentRect.width));
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  const scale = Math.min(1, available / width);
  return (
    <section className="min-w-0 rounded-xl border border-border bg-surface-muted p-2">
      <header className="mb-2 flex flex-wrap items-center justify-between gap-1 px-1 text-sm font-semibold">
        <h3>{title}</h3>
        {href && (
          <a
            className={btnSmSecondary}
            href={href}
            target="_blank"
            rel="noreferrer noopener"
            aria-label={l.open + ' · ' + title}
            title={l.open}
          >
            <ExternalLink size={15} />
          </a>
        )}
      </header>
      <div
        ref={box}
        className="relative mx-auto overflow-hidden rounded-lg"
        style={{ maxWidth: width, height: 'min(58vh, 750px)' }}
      >
        {href && scale > 0 ? (
          <iframe
            title={title}
            src={href}
            referrerPolicy="no-referrer"
            sandbox="allow-same-origin"
            className="absolute left-0 top-0 origin-top-left border-0 bg-white"
            style={{
              width,
              maxWidth: 'none',
              height: 100 / scale + '%',
              transform: 'scale(' + scale + ')',
            }}
          />
        ) : (
          !href && (
            <p className="flex h-full items-center justify-center text-sm text-muted">{l.noLive}</p>
          )
        )}
      </div>
    </section>
  );
}

function Comparison({
  data,
  current,
  future,
  close,
}: {
  data: Props;
  current: string | null;
  future: string;
  close: () => void;
}) {
  const { locale, t } = useI18n();
  const l = editionPreviewLabels[locale];
  const id = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const [width, setWidth] = useState<number>(1280);
  const [diff] = useState(() => changes(data));
  useEffect(() => {
    const node = dialog.current;
    node?.showModal();
    return () => node?.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      aria-labelledby={id}
      onCancel={close}
      data-testid="edition-comparison"
      className="m-auto max-h-[96dvh] w-[96vw] max-w-[1800px] overflow-y-auto rounded-2xl border border-border bg-surface p-3 text-foreground shadow-2xl backdrop:bg-black/50 sm:p-5"
    >
      <header className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id={id} className="min-w-0 break-words text-lg font-semibold">
          {l.compare} · <bdi>{data.slug}</bdi> {data.language}
        </h2>
        <div className="flex flex-wrap gap-1">
          {sizes.map(([key, pixels, Icon]) => (
            <button
              type="button"
              key={key}
              className={width === pixels ? btnSmSuccess : btnSmSecondary}
              aria-pressed={width === pixels}
              data-testid={'compare-' + key}
              onClick={() => setWidth(pixels)}
            >
              <Icon size={15} /> {l[key]} · {pixels}
            </button>
          ))}
        </div>
        <button
          type="button"
          aria-label={t('common.close')}
          className={btnSmSecondary}
          onClick={close}
        >
          <X size={18} />
        </button>
      </header>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <PageFrame title={l.current} href={current} width={width} />
        <PageFrame title={l.next} href={future} width={width} />
      </div>
      <h3 className="my-3 font-semibold">{l.changes}</h3>
      {!diff.length && <p className="text-sm text-muted">{l.same}</p>}
      {diff.slice(0, 100).map(({ path, before, after }, index) => (
        <div className="mb-3 text-sm [overflow-wrap:anywhere]" key={index}>
          <div className="mb-1 font-medium">
            <bdi>{path}</bdi>
          </div>
          <div className="grid gap-2 md:grid-cols-2">
            <del className="max-h-40 overflow-y-auto whitespace-pre-wrap rounded-lg bg-danger/5 p-2 text-muted">
              <span className="me-1 md:sr-only">{l.current}</span>
              <bdi>{value(before)}</bdi>
            </del>
            <ins className="max-h-40 overflow-y-auto whitespace-pre-wrap rounded-lg bg-primary/10 p-2 no-underline">
              <span className="me-1 md:sr-only">{l.next}</span>
              <bdi>{value(after)}</bdi>
            </ins>
          </div>
        </div>
      ))}
      {diff.length > 100 && <p className="text-sm text-muted">{l.limited}</p>}
    </dialog>
  );
}

export function EditionPreview(props: Props) {
  const { t, locale } = useI18n();
  const route = usePreviewRoute(props.kind, true);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [future, setFuture] = useState('');
  const live = buildPreviewUrl(route, props.slug, null, props.language);
  async function open(compare: boolean) {
    setBusy(true);
    setFailed(false);
    try {
      const response = await apiFetch(props.endpoint, { method: 'POST', cache: 'no-store' });
      if (!response.ok) throw Error();
      const { preview_token: token } = await response.json();
      if (!token) throw Error();
      const url = buildPreviewUrl(route, props.slug, token, props.language);
      if (!url) throw Error();
      if (compare) setFuture(url);
      else window.open(url, '_blank', 'noopener,noreferrer');
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  if (!live) return null;
  return (
    <>
      <button
        type="button"
        className={btnSecondary}
        disabled={props.disabled || busy}
        onClick={() => open(false)}
      >
        <Eye size={15} />
        {t('content.preview')}
      </button>
      <button
        type="button"
        className={btnSecondary}
        disabled={props.disabled || busy}
        data-testid="compare-edition"
        onClick={() => open(true)}
      >
        <Columns2 size={15} />
        {editionPreviewLabels[locale].compare}
      </button>
      {failed && (
        <p role="alert" className={alertError}>
          {t('content.previewError')}
        </p>
      )}
      {future && (
        <Comparison
          data={props}
          future={future}
          current={props.published ? live : null}
          close={() => setFuture('')}
        />
      )}
    </>
  );
}
