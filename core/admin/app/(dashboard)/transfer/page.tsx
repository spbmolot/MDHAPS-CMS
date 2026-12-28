'use client';

import { useMemo, useRef, useState } from 'react';
import { Check, FileCheck2, FileUp, RotateCcw } from 'lucide-react';

import { request, useTools } from '@/components/transfer/client';
import MediaTransfer from '@/components/transfer/MediaTransfer';
import MigrationReport from '@/components/transfer/MigrationReport';
import MigrationReview from '@/components/transfer/MigrationReview';
import {
  batchSize,
  formats,
  importPlan,
  inspect,
  readExport,
  review,
  type Created,
  type Plan,
  type Review,
  type Source,
} from '@/components/transfer/migration';
import {
  alertError,
  badgeMuted,
  btnPrimary,
  btnSecondary,
  cardClass,
  cardTitleClass,
  inputSmClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

const empty: Created[] = [];
const noMedia: Record<string, string> = {};

export default function ImportPage() {
  const { l, t, errorMessage } = useTools();
  const input = useRef<HTMLInputElement>(null);
  const [format, setFormat] = useState<Source['format']>('auto');
  const [dragging, setDragging] = useState(false);
  const [source, setSource] = useState<Source>();
  const [state, setState] = useState<Review>();
  const [busy, setBusy] = useState(false);
  const [mediaBusy, setMediaBusy] = useState(false);
  const [media, setMedia] = useState(noMedia);
  const [saved, setSaved] = useState<Created[]>(empty);
  const [error, setError] = useState('');
  const [interrupted, setInterrupted] = useState(false);
  const [progress, setProgress] = useState<{ count: number; total: number }>();
  const [done, setDone] = useState(false);
  const disabled = busy || mediaBusy;
  const rows = useMemo(() => (state ? inspect(state) : []), [state]);
  const urls = useMemo(
    () => [...new Set(state?.plan.items.flatMap((row) => row.media ?? []))],
    [state?.plan]
  );
  const step = done ? 2 : state ? 1 : 0;

  function reset() {
    setSource(undefined);
    setState(undefined);
    setMedia(noMedia);
    setSaved(empty);
    setError('');
    setDone(false);
    setInterrupted(false);
    setFormat('auto');
  }

  async function preview(file: Source, previous?: Review, uploads = noMedia) {
    const proposed = previous ? importPlan(inspect(previous)) : undefined;
    const plan = await request<Plan>('transfer/preview', 'POST', {
      migration: true,
      data: file.data,
      format: file.format,
      media: uploads,
      plan: proposed,
    });
    const next = review(plan, previous);
    setSource({ ...file, format: plan.format });
    setState(next);
    setInterrupted(false);
    return next;
  }

  async function read(list: FileList | null) {
    if (disabled || !list?.length) return;
    const files = Array.from(list);
    setBusy(true);
    setError('');
    setSource(undefined);
    setMedia(noMedia);
    try {
      const next = await readExport(files, format);
      setSource(next);
      await preview(next);
    } catch (err) {
      setError(
        err instanceof Error && err.message === 'invalid_batch' ? l.parts : errorMessage(err)
      );
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  }

  async function recheck(uploads = media, override = format) {
    if (!source || busy) return;
    setBusy(true);
    setError('');
    setMedia(uploads);
    try {
      await preview(state ? source : { ...source, format: override }, state, uploads);
    } catch (err) {
      setError(errorMessage(err));
      if (state) setInterrupted(true);
    } finally {
      setBusy(false);
    }
  }

  async function apply() {
    if (!state || !source || disabled || interrupted || !state.picked.size) return;
    setBusy(true);
    setError('');
    try {
      // Recalculate links and validate edited destinations before any writes.
      const changed = rows.some(
        (row) => (row.slug !== row.item.slug && row.selected) || (!row.selected && !row.item.issue)
      );
      const current = changed ? inspect(await preview(source, state, media)) : rows;
      const selection = current.filter((row) => row.selected);
      if (!selection.length || selection.some((row) => row.status !== 'ready')) return;
      const plan = importPlan(current);
      const total = selection.length;
      setProgress({ count: 0, total });
      for (let start = 0; start < total; start += batchSize) {
        const part = selection
          .slice(start, start + batchSize)
          .map(({ item, slug }) => ({ index: item.index, slug }));
        const { items } = await request<{ items: Created[] }>('transfer/apply', 'POST', {
          migration: true,
          data: source.data,
          format: source.format,
          selection: part,
          plan,
          media,
        });
        setSaved((previous) => [...previous, ...items]);
        setProgress({ count: start + items.length, total });
      }
      setDone(true);
      setSource(undefined);
    } catch (err) {
      setError(
        err instanceof Error && err.message === 'invalid_slug'
          ? t('contentForm.slugInvalid')
          : errorMessage(err)
      );
      // A disconnected request may have committed on the server. Reconcile with
      // the same export before permitting any further write or address change.
      setInterrupted(true);
    } finally {
      setProgress(undefined);
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5 min-w-0 [overflow-wrap:anywhere]">
      <header>
        <h1 className={pageTitleClass}>{t('nav.transfer')}</h1>
        <p className={pageDescriptionClass}>{l.intro}</p>
      </header>
      <ol className="flex items-start gap-2 sm:gap-5 text-sm">
        {[l.file, l.reviewStep, l.report].map((label, i) => (
          <li
            key={i}
            aria-current={step === i ? 'step' : undefined}
            className={
              'min-w-0 flex items-center gap-1.5 sm:gap-2 ' +
              (step === i ? 'font-semibold text-foreground' : 'text-muted') +
              (i < 2 ? ' flex-1 after:flex-1 after:border-t after:border-border' : '')
            }
          >
            <span
              className={
                'flex shrink-0 items-center justify-center rounded-full h-6 w-6 text-xs font-semibold ' +
                (i === step
                  ? 'bg-primary text-primary-foreground'
                  : i < step
                    ? 'text-success bg-success/10'
                    : 'bg-surface border border-border')
              }
            >
              {step > i ? <Check size={14} aria-hidden="true" /> : i + 1}
            </span>
            <span className={step === i ? '' : 'hidden sm:inline'}>{label}</span>
          </li>
        ))}
      </ol>
      {!state && (
        <section className={cardClass + ' p-4 sm:p-6 space-y-5'}>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="min-w-0 basis-64 grow">
              <h2 className={cardTitleClass}>{l.file}</h2>
              <p className="text-sm text-muted mt-1">{l.fileHint}</p>
            </div>
            <label className="block min-w-0 grow sm:max-w-[18rem]">
              <span className={labelClass}>{l.format}</span>
              <select
                className={inputSmClass}
                data-testid="transfer-format"
                value={format}
                disabled={disabled}
                onChange={(event) => {
                  const next = event.target.value as Source['format'];
                  setFormat(next);
                  if (source) void recheck(noMedia, next);
                }}
              >
                <option value="auto">{l.auto}</option>
                {Object.entries(formats).map(([key, title]) => (
                  <option value={key} key={key}>
                    {title}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div
            className={
              'flex flex-col items-center gap-3 rounded-xl border-2 border-dashed p-5 sm:py-10 text-center transition-colors ' +
              (dragging
                ? 'border-primary bg-primary/10'
                : 'border-border-strong bg-surface-muted/50')
            }
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              void read(event.dataTransfer.files);
            }}
          >
            <span className="rounded-2xl bg-primary/10 text-primary p-4">
              <FileUp size={28} aria-hidden="true" />
            </span>
            <h3 className="font-semibold">{source?.name || l.drop}</h3>
            <p className="text-sm text-muted">{l.parts}</p>
            <input
              className="hidden"
              type="file"
              multiple
              ref={input}
              data-testid="transfer-file"
              aria-label={l.upload}
              accept=".xml,.wxr,.csv,.json,.rss,.atom,.jsonfeed"
              disabled={disabled}
              onChange={(e) => void read(e.currentTarget.files)}
            />
            <button
              type="button"
              className={btnPrimary}
              disabled={disabled}
              onClick={() => input.current?.click()}
            >
              {l.upload}
            </button>
            {source && error && (
              <button
                type="button"
                className={btnSecondary}
                disabled={disabled}
                onClick={() => void recheck()}
              >
                {l.recheck}
              </button>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {Object.entries(formats).map(([key, title]) => (
              <span dir="ltr" className={badgeMuted} key={key}>
                {title}
              </span>
            ))}
          </div>
          {(format === 'auto' || format === 'csv') && (
            <p className="text-xs text-muted">
              CSV · <code dir="ltr">type,slug,title,body,excerpt</code>
            </p>
          )}
        </section>
      )}
      {state && source && (
        <div className={cardClass + ' flex flex-wrap items-center gap-3 px-4 py-3 sm:px-6'}>
          <FileCheck2 size={21} aria-hidden="true" className="text-success shrink-0" />
          <span className="min-w-0 flex-1 basis-44 text-sm font-semibold">{source.name}</span>
          <span dir="ltr" className={badgeMuted}>
            {formats[state.plan.format]}
          </span>
          <button
            type="button"
            className={btnSecondary}
            data-testid="transfer-restart"
            onClick={reset}
            disabled={disabled}
          >
            <RotateCcw size={15} aria-hidden="true" />
            {l.restart}
          </button>
        </div>
      )}
      {busy && (
        <div role="status" className="text-sm text-muted space-y-2">
          {progress ? (
            <>
              <span>
                {l.progress} · {progress.count} / {progress.total}
              </span>
              <progress
                className="w-full accent-primary block h-2"
                aria-label={l.progress}
                data-testid="transfer-progress"
                value={progress.count}
                max={progress.total}
              />
            </>
          ) : (
            t('common.loading')
          )}
        </div>
      )}
      {error && (
        <div role="alert" className={alertError + ' space-y-2'}>
          <p>{error}</p>
          {interrupted && <p>{l.interrupted}</p>}
        </div>
      )}
      {state && !done && (
        <>
          {!!urls.length && (
            <MediaTransfer
              urls={urls}
              disabled={
                busy || interrupted || rows.some((row) => row.selected && row.status !== 'ready')
              }
              value={media}
              onBusy={setMediaBusy}
              onChange={(value: Record<string, string>) => void recheck(value)}
            />
          )}
          <MigrationReview
            review={state}
            rows={rows}
            disabled={disabled}
            interrupted={interrupted}
            media={media}
            saved={saved}
            update={(next) => {
              setError('');
              setState(next);
            }}
            submit={() => void apply()}
            recheck={() => void recheck()}
          />
        </>
      )}
      {done && <MigrationReport rows={rows} saved={saved} media={media} restart={reset} />}
    </div>
  );
}
