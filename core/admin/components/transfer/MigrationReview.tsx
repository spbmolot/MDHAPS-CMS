'use client';

import { useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CircleMinus,
  History,
  Import,
  List,
  RefreshCw,
  Search,
  WandSparkles,
} from 'lucide-react';

import {
  alertWarning,
  badgeMuted,
  badgeSuccess,
  badgeWarning,
  btnPrimary,
  btnSecondary,
  btnSmSecondary,
  cardClass,
  cardTitleClass,
  checkboxClass,
  inputSmClass,
  labelClass,
} from '@/components/ui';

import { useTools } from './client';
import { DraftLink, Pagination, ReportDownloads } from './MigrationReport';
import { editable, type Created, type Entry, type Review } from './migration';
import { PrivatePreview } from './PrivatePreview';

const pageSize = 30;
const filters = ['all', 'ready', 'conflicts', 'imported', 'skipped', 'warnings'] as const;
type Filter = (typeof filters)[number] | 'selected';
const icons = {
  all: List,
  ready: CheckCircle2,
  conflicts: ArrowRight,
  imported: History,
  skipped: CircleMinus,
  warnings: AlertTriangle,
};

function matches(row: Entry, filter: Filter) {
  switch (filter) {
    case 'all':
      return true;
    case 'selected':
      return row.selected;
    case 'ready':
      return row.status === 'ready';
    case 'imported':
      return row.status === 'imported';
    case 'conflicts':
      return editable(row.item) && row.status !== 'ready';
    case 'skipped':
      return !editable(row.item) && row.status !== 'imported';
    case 'warnings':
      return !!row.item.warnings?.length;
  }
}

function warningKey(code: string) {
  switch (code) {
    case 'media':
    case 'markup':
    case 'slug':
    case 'links':
    case 'shortcode':
    case 'theme':
      return code;
    case 'changed':
      return 'sourceChanged';
    default:
      return 'partial';
  }
}

function Preview({ row, selected }: { row: Entry; selected: Record<string, string> }) {
  const { l } = useTools();
  const { fields, warnings, media } = row.item;
  return (
    <>
      {warnings && (
        <ul className="space-y-1 text-xs text-warning" data-testid="transfer-warnings">
          {[...new Set(warnings.map(warningKey))].map((key) => (
            <li key={key} className="flex gap-1.5 items-start">
              <AlertTriangle size={14} className="shrink-0" aria-hidden="true" />
              <span>
                {l[key]}
                {key === 'media' && !!media?.length && ' · ' + media.length}
              </span>
            </li>
          ))}
        </ul>
      )}
      {fields && (
        <div className="flex flex-wrap gap-x-5">
          <PrivatePreview fields={fields} media={selected} />
          <details className="mt-2 min-w-0 text-sm open:w-full">
            <summary className="cursor-pointer text-primary">{l.html}</summary>
            <pre
              data-testid="transfer-html"
              dir="ltr"
              className="mt-2 rounded-lg bg-surface-muted p-3 text-xs whitespace-pre-wrap max-h-56 overflow-auto [overflow-wrap:anywhere]"
            >
              {fields.body.replace(/\/api\/transfer\/stage\/[0-9a-f]{32}\/media\//g, '…/')}
            </pre>
          </details>
        </div>
      )}
    </>
  );
}

type Props = {
  review: Review;
  rows: Entry[];
  disabled: boolean;
  interrupted: boolean;
  saved: Created[];
  media: Record<string, string>;
  published: Record<string, string>;
  update: (next: Review) => void;
  submit: () => void;
  recheck: () => void;
};

export default function MigrationReview({
  review,
  rows,
  disabled,
  interrupted,
  saved,
  media,
  published,
  update,
  submit,
  recheck,
}: Props) {
  const { l, d, t } = useTools();
  const confirmation = useRef<HTMLDialogElement>(null);
  const [filter, setFilter] = useState<Filter>('all');
  const [query, setQuery] = useState('');
  const [position, setPosition] = useState(0);
  const { picked, slugs } = review;
  const search = query.trim().toLowerCase();
  const results = rows.filter(
    (row) =>
      matches(row, filter) &&
      (!search ||
        [row.item.fields?.title, row.item.source_url, row.item.type, row.slug, row.item.slug].some(
          (s) => s?.toLowerCase().includes(search)
        ))
  );
  const count = Math.ceil(results.length / pageSize);
  const page = Math.min(position, Math.max(count - 1, 0));
  const ready = results.filter((row) => row.status === 'ready');
  const suggested = results.filter((row) => row.suggestion);
  const blocked = rows.some((row) => row.selected && row.status !== 'ready');
  const locked = disabled || interrupted;

  function chooseView(next: Filter) {
    setFilter(next);
    setPosition(0);
  }
  function select(indices: number[], include: boolean) {
    const next = new Set(picked);
    for (const i of indices) {
      if (include) next.add(i);
      else next.delete(i);
    }
    update({ ...review, picked: next });
  }
  function rename(entries: Entry[]) {
    const next = { ...slugs };
    const selection = new Set(picked);
    for (const { item, suggestion } of entries) {
      if (!suggestion) continue;
      selection.add(item.index);
      next[item.index] = suggestion;
    }
    update({ ...review, slugs: next, picked: selection });
  }

  return (
    <section className={cardClass + ' min-w-0'} data-testid="transfer-plan">
      <div className="space-y-4 p-4 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className={cardTitleClass}>{l.review}</h2>
          <ReportDownloads rows={rows} saved={saved} media={published} />
        </div>
        <div
          className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6"
          role="group"
          aria-label={t('content.colStatus')}
        >
          {filters.map((key) => {
            const Icon = icons[key];
            const number = rows.filter((row) => matches(row, key)).length;
            const tone =
              key === 'ready'
                ? 'text-success'
                : key === 'warnings' || key === 'conflicts'
                  ? 'text-warning'
                  : 'text-primary';
            return (
              <button
                key={key}
                type="button"
                aria-pressed={filter === key}
                data-testid={'transfer-filter-' + key}
                className={
                  'flex flex-col gap-1 rounded-xl border p-3 text-start transition-colors focus-visible:outline-primary ' +
                  (filter === key
                    ? 'border-primary bg-primary/5'
                    : 'border-border hover:bg-surface-muted')
                }
                onClick={() => chooseView(key)}
              >
                <span className="flex w-full items-center justify-between gap-1 font-semibold text-xl tabular-nums">
                  {number}
                  <Icon aria-hidden="true" size={17} className={tone} />
                </span>
                <span className="text-xs font-medium text-muted">{l[key]}</span>
              </button>
            );
          })}
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <label className="relative flex-1 basis-60 min-w-0">
            <Search
              size={16}
              className="pointer-events-none absolute start-3 top-1/2 -translate-y-1/2 text-muted"
              aria-hidden="true"
            />
            <input
              data-testid="transfer-search"
              type="search"
              placeholder={l.filter}
              aria-label={l.filter}
              className={inputSmClass + ' !ps-9'}
              value={query}
              onChange={(e) => {
                setQuery(e.currentTarget.value);
                setPosition(0);
              }}
            />
          </label>
          <button
            type="button"
            data-testid="transfer-filter-selected"
            aria-pressed={filter === 'selected'}
            className={btnSmSecondary + (filter === 'selected' ? ' ring-1 ring-primary' : '')}
            onClick={() => chooseView(filter === 'selected' ? 'all' : 'selected')}
          >
            {l.selected} · {picked.size}
          </button>
          <button
            type="button"
            className={btnSmSecondary}
            data-testid="transfer-clear"
            disabled={locked || !picked.size}
            onClick={() => update({ ...review, picked: new Set() })}
          >
            {l.clear}
          </button>
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          <button
            type="button"
            className={btnSmSecondary}
            data-testid="transfer-ready"
            disabled={locked || !ready.some((row) => !row.selected)}
            onClick={() =>
              select(
                ready.map((row) => row.item.index),
                true
              )
            }
          >
            <CheckCircle2 size={15} className="shrink-0" aria-hidden="true" />
            {l.selectReady} · {ready.length}
          </button>
          {!!suggested.length && (
            <button
              type="button"
              className={btnSmSecondary}
              data-testid="transfer-suggest"
              disabled={locked}
              onClick={() => rename(suggested)}
            >
              <WandSparkles size={15} className="shrink-0" aria-hidden="true" />
              {l.rename} · {suggested.length}
            </button>
          )}
        </div>
        {blocked && (
          <p className={alertWarning} role="alert">
            {l.blocked}
          </p>
        )}
        <div className="flex items-center gap-2 flex-wrap justify-between">
          <button
            type="button"
            className={btnSecondary}
            data-testid="transfer-recheck"
            disabled={disabled || (!interrupted && blocked)}
            onClick={() => {
              chooseView('all');
              setQuery('');
              recheck();
            }}
          >
            <RefreshCw size={16} className="shrink-0" aria-hidden="true" />
            {l.recheck}
          </button>
          <button
            type="button"
            className={btnPrimary}
            data-testid="transfer-apply"
            disabled={locked || !picked.size || blocked}
            onClick={() => confirmation.current?.showModal()}
          >
            <Import size={17} className="shrink-0" aria-hidden="true" />
            {l.import} · {picked.size}
          </button>
        </div>
      </div>
      <dialog
        ref={confirmation}
        aria-labelledby="transfer-title"
        className="m-auto w-[min(94vw,520px)] p-5 space-y-4 rounded-2xl bg-surface text-foreground shadow-pop backdrop:bg-black/40"
      >
        <h2 className={cardTitleClass} id="transfer-title">
          {l.import} · {picked.size}
        </h2>
        <p className="text-sm">{d.exposure}</p>
        <div className="flex flex-wrap gap-2">
          <button
            className={btnSecondary}
            type="button"
            data-testid="transfer-back"
            onClick={() => confirmation.current?.close()}
          >
            {t('common.cancel')}
          </button>
          <button
            className={btnPrimary}
            type="button"
            data-testid="transfer-confirm"
            disabled={locked || !picked.size || blocked}
            onClick={() => {
              confirmation.current?.close();
              submit();
            }}
          >
            {l.import}
          </button>
        </div>
      </dialog>
      {!results.length && (
        <p role="status" className="border-t border-border p-6 text-muted text-sm text-center">
          {l.empty}
        </p>
      )}
      {results.slice(page * pageSize, page * pageSize + pageSize).map((row) => {
        const { item, selected, status, slug, suggestion, invalid, url } = row;
        const i = item.index;
        const conflict = status === 'duplicate' || status === 'reserved';
        const title = item.fields?.title || '#' + (i + 1);
        return (
          <article
            key={i}
            data-testid={'transfer-row-' + i}
            className="flex min-w-0 items-start gap-3 border-t border-border p-4 sm:px-6 [overflow-wrap:anywhere]"
          >
            <input
              type="checkbox"
              className={checkboxClass + ' mt-1 shrink-0'}
              aria-label={title}
              disabled={!editable(item) || locked}
              checked={selected}
              onChange={(event) => select([i], event.currentTarget.checked)}
            />
            <div className="grid min-w-0 flex-1 items-start gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,38%)]">
              <div className="min-w-0 space-y-2">
                <h3 className="text-sm font-semibold">
                  <bdi>{title}</bdi>
                </h3>
                <div className="flex flex-wrap items-center gap-1.5">
                  {item.type && (
                    <span dir="ltr" className={badgeMuted}>
                      {item.type}
                    </span>
                  )}
                  {item.source_status && (
                    <span className={badgeMuted + ' !whitespace-normal'}>{item.source_status}</span>
                  )}
                  <span
                    className={
                      (status === 'ready'
                        ? badgeSuccess
                        : status === 'imported'
                          ? badgeMuted
                          : badgeWarning) + ' !whitespace-normal'
                    }
                  >
                    {conflict ? l.conflicts : l[status]}{' '}
                    {item.errors?.map((error) => error.field).join(', ')}
                  </span>
                </div>
                {item.source_url && (
                  <p className="text-xs text-muted">
                    {l.oldUrl} · <bdi dir="ltr">{item.source_url}</bdi>
                  </p>
                )}
                <Preview row={row} selected={media} />
              </div>
              <div className="min-w-0 space-y-1.5">
                {editable(item) && (
                  <>
                    <label className={labelClass} htmlFor={'import-slug-' + i}>
                      {t('contentForm.slug')}
                    </label>
                    <input
                      id={'import-slug-' + i}
                      dir="ltr"
                      maxLength={255}
                      className={inputSmClass}
                      disabled={locked}
                      value={slug}
                      aria-invalid={invalid || conflict}
                      aria-describedby={invalid || conflict ? 'import-error-' + i : undefined}
                      onChange={(e) =>
                        update({ ...review, slugs: { ...slugs, [i]: e.currentTarget.value } })
                      }
                    />
                    {(invalid || conflict) && (
                      <p className="text-sm text-danger" id={'import-error-' + i}>
                        {invalid
                          ? t('contentForm.slugInvalid')
                          : status === 'reserved'
                            ? l.reserved
                            : l.duplicate}
                      </p>
                    )}
                    {suggestion && (
                      <button
                        type="button"
                        className={btnSmSecondary + ' max-w-full flex-wrap'}
                        disabled={locked}
                        onClick={() => rename([row])}
                        data-testid={'transfer-suggest-' + i}
                      >
                        {l.use}{' '}
                        <bdi className="min-w-0" dir="ltr">
                          {suggestion}
                        </bdi>
                      </button>
                    )}
                  </>
                )}
                {status === 'imported' && item.type && slug && (
                  <DraftLink type={item.type} slug={slug} />
                )}
                {!!url && (
                  <p className="text-xs text-muted">
                    {l.newUrl} · <bdi dir="ltr">{url}</bdi>
                  </p>
                )}
              </div>
            </div>
          </article>
        );
      })}
      <Pagination page={page} count={count} change={setPosition} />
    </section>
  );
}
