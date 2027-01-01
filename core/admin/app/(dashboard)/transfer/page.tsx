'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import { Check, Globe2, FileCheck2, FileUp, Layers, RotateCcw } from 'lucide-react';

import { request, useTools } from '@/components/transfer/client';
import { useAccess } from '@/lib/access';
import DomainTransfer, {
  Expiry,
  Rights,
  WordPressSummary,
  stageInfo,
  type Stage,
} from '@/components/transfer/DomainTransfer';
import { PhotoSelection } from '@/components/transfer/PrivatePreview';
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

const WordPressBatches = dynamic(() => import('@/components/transfer/WordPressBatches'));
type Mode = 'domain' | 'file' | 'batches';
type Input = Source | { name: string; domain: string };
type Links = Record<string, string>;
const empty: Created[] = [];
const noMedia: Record<string, string> = {};

export default function ImportPage() {
  const { d, l, t, errorMessage } = useTools();
  const { can } = useAccess();
  const canUseDomain = can('settings:manage');
  const [mode, setMode] = useState<Mode>(canUseDomain ? 'domain' : 'file');
  const domain = mode === 'domain';
  const [verifiedSite, setVerifiedSite] = useState<string>();
  const assignedStage = useRef<string | undefined>(undefined);
  const [rights, setRights] = useState(false);
  const [domainBusy, setDomainBusy] = useState(false);
  const [cleanupFailed, setCleanupFailed] = useState(false);
  const [stage, setStage] = useState<Stage>();
  const stageId = stage?.id;
  const [catalog, setCatalog] = useState(noMedia);
  const [published, setPublished] = useState(noMedia);
  // Cleanup on cancellation, completion or navigation. Server-side expiry
  // also covers closed tabs, broken connections and interrupted uploads.
  useEffect(() => {
    if (!stageId) return;
    return () => {
      // Once a background job may own the proof, only the server may expire it.
      // A lost response does not mean the job failed to start.
      if (assignedStage.current === stageId) return;
      void request('transfer/stage/' + stageId, 'DELETE').catch(() => {
        setCleanupFailed(true);
      });
    };
  }, [stageId]);

  const input = useRef<HTMLInputElement>(null);
  const pendingFile = useRef<AbortController | null>(null);
  useEffect(() => () => pendingFile.current?.abort(), []);
  const [format, setFormat] = useState<Source['format']>('auto');
  const [dragging, setDragging] = useState(false);
  const [source, setSource] = useState<Input>();
  const [state, setState] = useState<Review>();
  const [busy, setBusy] = useState(false);
  const [mediaBusy, setMediaBusy] = useState(false);
  const [media, setMedia] = useState(noMedia);
  const [saved, setSaved] = useState<Created[]>(empty);
  const [error, setError] = useState('');
  const [interrupted, setInterrupted] = useState(false);
  const [progress, setProgress] = useState<{ count: number; total: number }>();
  const [done, setDone] = useState(false);
  // Expiring a preview unmounts the gallery and revokes any visible blobs.
  const [expiredId, setExpiredId] = useState<string>();
  const expired = !!stageId && stageId === expiredId;
  const reviewing = !!state && !done;
  useEffect(() => {
    if (!stage || !reviewing) return;
    const timer = window.setTimeout(
      () => setExpiredId(stage.id),
      Math.max(0, stage.until - Date.now())
    );
    return () => window.clearTimeout(timer);
  }, [stage, reviewing]);
  const disabled = busy || mediaBusy;
  const rows = useMemo(() => (state ? inspect(state) : []), [state]);
  const urls = useMemo(
    () => [...new Set(state?.plan.items.flatMap((row) => row.media ?? []))],
    [state?.plan]
  );
  const step = done ? 2 : state ? 1 : 0;

  function reset() {
    setVerifiedSite(undefined);
    setRights(false);
    setStage(undefined);
    setCatalog(noMedia);
    setPublished(noMedia);
    setSource(undefined);
    setState(undefined);
    setMedia(noMedia);
    setSaved(empty);
    setError('');
    setDone(false);
    setInterrupted(false);
    setFormat('auto');
  }

  async function getStage() {
    if (stage) return stage.id;
    const result = await request<{ id: string; expires_in: number }>('transfer/stage', 'POST', {
      rights,
    });
    setCleanupFailed(false);
    setStage(stageInfo(result));
    return result.id;
  }

  function transferData(input: Input, uploads: Links | undefined, fileStage = stageId) {
    const consent = { migration: true, rights: 'domain' in input || rights };
    return 'domain' in input
      ? { ...consent, stage: input.domain, include_media: uploads && Object.keys(uploads) }
      : {
          ...consent,
          data: input.data,
          format: input.format,
          stage: fileStage,
          media: uploads ?? noMedia,
        };
  }

  async function preview(
    input: Input,
    {
      previous,
      uploads,
      fileStage,
      signal,
    }: { previous?: Review; uploads?: Links; fileStage?: string; signal?: AbortSignal } = {}
  ) {
    const proposed = previous ? importPlan(inspect(previous)) : undefined;
    const { media: images, ...plan } = await request<Plan & { media?: Links }>(
      'transfer/preview',
      'POST',
      {
        ...transferData(input, uploads, fileStage),
        plan: proposed,
      },
      signal
    );
    signal?.throwIfAborted();
    const next = review(plan, previous);
    setSource('domain' in input ? input : { ...input, format: plan.format });
    if ('domain' in input && !previous) {
      setCatalog(images ?? noMedia);
      setMedia(images ?? noMedia);
    }
    setState(next);
    setInterrupted(false);
    return next;
  }

  async function read(list: FileList | null) {
    if (!rights || disabled || !list?.length) return;
    pendingFile.current?.abort();
    const controller = new AbortController();
    pendingFile.current = controller;
    const { signal } = controller;
    const files = Array.from(list);
    setBusy(true);
    setError('');
    setSource(undefined);
    setMedia(noMedia);
    try {
      const next = await readExport(files, format, signal);
      signal.throwIfAborted();
      setSource(next);
      await preview(next, { signal });
    } catch (err) {
      if (signal.aborted) return;
      setError(
        err instanceof Error && err.message === 'invalid_batch' ? l.parts : errorMessage(err)
      );
    } finally {
      if (pendingFile.current === controller) {
        pendingFile.current = null;
        setBusy(false);
        if (input.current) input.current.value = '';
      }
    }
  }

  async function recheck(uploads = media, override = format, fileStage?: string) {
    if (!source || busy || (!state && !rights)) return;
    setBusy(true);
    setError('');
    setMedia(uploads);
    try {
      await preview(state || 'domain' in source ? source : { ...source, format: override }, {
        previous: state,
        uploads,
        fileStage,
      });
    } catch (err) {
      setError(errorMessage(err));
      if (state) setInterrupted(true);
    } finally {
      setBusy(false);
    }
  }

  async function apply() {
    if (!state || !source || disabled || interrupted || expired || !state.picked.size) return;
    setBusy(true);
    setError('');
    try {
      // Recalculate links and validate edited destinations before any writes.
      const changed = rows.some(
        (row) => (row.slug !== row.item.slug && row.selected) || (!row.selected && !row.item.issue)
      );
      const current = changed
        ? inspect(await preview(source, { previous: state, uploads: media }))
        : rows;
      const selection = current.filter((row) => row.selected);
      if (!selection.length || selection.some((row) => row.status !== 'ready')) return;
      const plan = importPlan(current);
      const total = selection.length;
      setProgress({ count: 0, total });
      for (let start = 0; start < total; start += batchSize) {
        const part = selection
          .slice(start, start + batchSize)
          .map(({ item, slug }) => ({ index: item.index, slug }));
        const { items, media: stored } = await request<{ items: Created[]; media?: Links }>(
          'transfer/apply',
          'POST',
          {
            ...transferData(source, media),
            confirm: true,
            selection: part,
            plan,
          }
        );
        if (stored) setPublished((previous) => ({ ...previous, ...stored }));
        setSaved((previous) => [...previous, ...items]);
        setProgress({ count: start + items.length, total });
      }
      setStage(undefined);
      setCatalog(noMedia);
      setMedia(noMedia);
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
        {mode !== 'batches' && <p className={pageDescriptionClass}>{l.intro}</p>}
      </header>
      {mode !== 'batches' && (
        <ol className="flex items-start gap-2 sm:gap-5 text-sm">
          {[d.source, l.reviewStep, l.report].map((label, i) => (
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
      )}
      {!state && canUseDomain && !stage && (
        <div
          role="group"
          aria-label={d.source}
          className="grid grid-cols-2 sm:grid-cols-3 gap-1 rounded-xl bg-surface-muted p-1 w-full sm:max-w-2xl"
        >
          {(['domain', 'file', 'batches'] as const).map((choice) => {
            const Icon = choice === 'domain' ? Globe2 : choice === 'file' ? FileUp : Layers;
            return (
              <button
                key={choice}
                type="button"
                data-testid={'transfer-' + choice + '-mode'}
                disabled={disabled || domainBusy}
                aria-pressed={choice === mode}
                className={
                  'min-w-0 flex items-center justify-center gap-2 py-2 px-3 text-sm font-semibold rounded-lg ' +
                  (choice === 'batches' ? 'col-span-2 sm:col-span-1 ' : '') +
                  (choice === mode
                    ? 'bg-surface text-primary shadow-sm'
                    : 'text-muted hover:text-foreground')
                }
                onClick={() => {
                  if (choice !== mode) {
                    reset();
                    setMode(choice);
                  }
                }}
              >
                <Icon size={16} aria-hidden className="shrink-0" />
                {choice === 'domain' ? d.domain : choice === 'file' ? l.file : d.wpBatches}
              </button>
            );
          })}
        </div>
      )}
      {!state && domain && (
        <DomainTransfer
          stage={stage}
          onStage={(stage) => {
            if (stage) setCleanupFailed(false);
            setStage(stage);
          }}
          onBusy={setDomainBusy}
          onBatches={(site) => {
            setVerifiedSite(site);
            setMode('batches');
          }}
          onReady={async (site, id, signal) => {
            await preview({ name: site, domain: id }, { signal });
          }}
        />
      )}
      {canUseDomain && mode === 'batches' && (
        <WordPressBatches
          stage={stage}
          onStage={(value) => {
            if (value) setCleanupFailed(false);
            setStage(value);
          }}
          verifiedSite={verifiedSite}
          onVerified={setVerifiedSite}
          onAssign={() => {
            assignedStage.current = stageId;
          }}
          onBusy={setDomainBusy}
        />
      )}
      {!state && mode === 'file' && (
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
                  if (source && rights) void recheck(noMedia, next);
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
          <Rights checked={rights} disabled={disabled} change={setRights} />
          <div
            className={
              'flex flex-col items-center gap-3 rounded-xl border-2 border-dashed p-5 sm:py-10 text-center transition-colors ' +
              (dragging
                ? 'border-primary bg-primary/10'
                : 'border-border-strong bg-surface-muted/50')
            }
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(rights);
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
              disabled={disabled || !rights}
              onChange={(e) => void read(e.currentTarget.files)}
            />
            <button
              type="button"
              className={btnPrimary}
              disabled={disabled || !rights}
              onClick={() => input.current?.click()}
            >
              {l.upload}
            </button>
            {source && error && (
              <button
                type="button"
                className={btnSecondary}
                disabled={disabled || !rights}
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
          <span className="min-w-0 flex-1 basis-44 text-sm font-semibold">
            <bdi>{source.name}</bdi>
          </span>
          {stage && <Expiry stage={stage} />}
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
            {stage ? t('common.cancel') : l.restart}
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
      {cleanupFailed && (
        <div role="alert" className={alertError}>
          {d.cleanupFailed}
        </div>
      )}
      {error && (
        <div role="alert" className={alertError + ' space-y-2'}>
          <p>{error}</p>
          {interrupted && <p>{l.interrupted}</p>}
        </div>
      )}
      {expired && (
        <div role="alert" className={alertError}>
          {d.expired}
        </div>
      )}
      {state?.plan.wp_counts && !expired && <WordPressSummary counts={state.plan.wp_counts} />}
      {state && !done && !expired && (
        <>
          {domain && <p className="text-sm text-muted">{d.cleanup}</p>}
          {!domain && !!urls.length && (
            <MediaTransfer
              urls={urls}
              disabled={
                busy || interrupted || rows.some((row) => row.selected && row.status !== 'ready')
              }
              value={catalog}
              getStage={getStage}
              onBusy={setMediaBusy}
              onChange={(value: Links, fileStage: string) => {
                setCatalog(value);
                const additions = Object.entries(value).filter(([src]) => !catalog[src]);
                void recheck({ ...media, ...Object.fromEntries(additions) }, format, fileStage);
              }}
            />
          )}
          <PhotoSelection
            catalog={catalog}
            selected={media}
            disabled={
              disabled || interrupted || rows.some((row) => row.selected && row.status !== 'ready')
            }
            change={(value) => void recheck(value)}
          />
          <MigrationReview
            published={published}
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
      {done && <MigrationReport rows={rows} saved={saved} media={published} restart={reset} />}
    </div>
  );
}
