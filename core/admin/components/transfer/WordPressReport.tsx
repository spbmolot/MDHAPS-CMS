'use client';

import { useEffect, useState } from 'react';
import { Download, RefreshCw } from 'lucide-react';

import { apiFetch } from '@/lib/api';
import {
  alertError,
  btnSmSecondary,
  cardClass,
  cardTitleClass,
  inputSmClass,
  labelClass,
} from '@/components/ui';

import { request } from './client';
import { Pagination } from './MigrationReport';
import { jobPath, type WordPressJob, useWordPress } from './wordpress';

type Kind = 'all' | 'post' | 'page' | 'image' | 'link';
type Entry = {
  kind: Exclude<Kind, 'all'>;
  wp_id: number;
  source_url: string;
  target_url: string;
  state: string;
  reason?: string;
  content_id?: string;
  version?: number;
};
type Report = { total: number; items: Entry[]; counts: Record<string, number> };
const limit = 50;

function Result({ item }: { item: Entry }) {
  const { kind, l, describe, locale } = useWordPress();
  const warning = [
    'conflict',
    'not_found',
    'chain',
    'cycle',
    'missing',
    'invalid',
    'unavailable',
  ].includes(item.state);
  const labels = [
    ...new Set(
      [
        describe(item.state),
        item.reason === 'imported' ? l.imported : item.reason && describe(item.reason),
      ].filter(Boolean)
    ),
  ];
  return (
    <article
      className="grid gap-2 border-t border-border p-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] sm:px-6 text-sm [overflow-wrap:anywhere]"
      data-testid="wp-row"
    >
      <div className="space-y-1 min-w-0">
        <h4 className="font-semibold">
          {kind[item.kind]} {!!item.wp_id && <bdi dir="ltr">#{item.wp_id}</bdi>}
        </h4>
        <p className={warning ? 'text-warning font-medium' : 'text-muted'}>{labels.join(' · ')}</p>
      </div>
      <dl className="min-w-0 space-y-1">
        {[
          [l.oldUrl, item.source_url],
          [l.newUrl, item.target_url],
        ].map(
          ([label, value]) =>
            value && (
              <div className="grid sm:grid-cols-[7rem_minmax(0,1fr)] gap-x-2 min-w-0" key={label}>
                <dt className="text-muted">{label}</dt>
                <dd className="min-w-0">
                  <bdi dir="ltr" className="select-all">
                    {value}
                  </bdi>
                </dd>
              </div>
            )
        )}
        {item.content_id && (
          <div className="text-xs text-muted">
            <dt className="inline">MDHAPS · </dt>
            <dd className="inline">
              <bdi dir="ltr">{item.content_id}</bdi>{' '}
              {!!item.version && <bdi dir="ltr">v{item.version.toLocaleString(locale)}</bdi>}
            </dd>
          </div>
        )}
      </dl>
    </article>
  );
}

function Downloads({ path }: { path: string }) {
  const { w, l, t, explain } = useWordPress();
  const [busy, setBusy] = useState('');
  const [error, setError] = useState<unknown>();
  async function download(file: string) {
    setBusy(file);
    setError(undefined);
    try {
      const response = await apiFetch('/api/' + path + '/' + file);
      if (!response.ok)
        throw new Error(
          response.status === 403 ? 'forbidden' : response.status === 404 ? 'job_missing' : 'failed'
        );
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = 'mdhaps-wordpress-' + file;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
    } catch (err) {
      setError(err);
    } finally {
      setBusy('');
    }
  }
  const files = [
    ['report.csv', l.report + ' · CSV'],
    ['redirects.csv', w.redirects + ' · CSV'],
    ['summary.json', w.summary + ' · JSON'],
  ];
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={l.download}>
      {files.map(([file, label]) => (
        <button
          key={file}
          data-testid={'wp-download-' + file}
          className={btnSmSecondary + ' max-w-full'}
          type="button"
          disabled={!!busy}
          onClick={() => void download(file)}
        >
          <Download aria-hidden size={14} className="shrink-0" />
          {busy === file ? t('common.loading') : label}
        </button>
      ))}
      {!!error && (
        <p role="alert" className={alertError}>
          {explain(error)}
        </p>
      )}
    </div>
  );
}

// A report can contain tens of thousands of rows. Page on the server and keep
// this view stable while a background job writes new batches.
export default function WordPressReport({ job }: { job: WordPressJob }) {
  const { w, l, d, kind, t, locale, describe, explain } = useWordPress();
  const [group, setGroup] = useState<Kind>('all');
  const [state, setState] = useState('');
  const [page, setPage] = useState(0);
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState<unknown>();
  const [refresh, setRefresh] = useState(0);
  const path = jobPath(job);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const params = new URLSearchParams({
      kind: group,
      offset: String(page * limit),
      limit: String(limit),
    });
    if (state) params.set('state', state);
    setError(undefined);
    setReport(undefined);
    void request<Report>(path + '/report?' + params, 'GET', undefined, signal)
      .then((value) => {
        if (signal.aborted) return;
        const last = Math.max(0, Math.ceil(value.total / limit) - 1);
        if (page > last) setPage(last);
        else setReport(value);
      })
      .catch((err) => {
        if (!signal.aborted) setError(err);
      });
    return () => controller.abort();
  }, [path, group, state, page, refresh, job.status, job.phase]);

  const counts = report?.counts ?? {};
  const options = new Set(Object.keys(counts));
  if (state) options.add(state);
  return (
    <section className={cardClass + ' min-w-0'} data-testid="wp-report">
      <div className="p-4 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <h3 className={cardTitleClass}>
            {l.report}{' '}
            {report && (
              <span className="text-muted tabular-nums">
                {' '}
                · {report.total.toLocaleString(locale)}
              </span>
            )}
          </h3>
          <button
            type="button"
            className={btnSmSecondary}
            data-testid="wp-refresh-report"
            onClick={() => setRefresh((n) => n + 1)}
          >
            <RefreshCw aria-hidden size={14} />
            {t('dashboard.refresh')}
          </button>
        </div>
        <Downloads path={path} />
        <p className="text-sm text-muted">{w.mapHint}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="min-w-0">
            <span className={labelClass}>{d.source}</span>
            <select
              value={group}
              className={inputSmClass}
              data-testid="wp-kind"
              onChange={(event) => {
                setPage(0);
                setState('');
                setGroup(event.target.value as Kind);
              }}
            >
              {Object.entries(kind).map(([key, title]) => (
                <option value={key} key={key}>
                  {title}
                </option>
              ))}
            </select>
          </label>
          <label className="min-w-0">
            <span className={labelClass}>{t('contentForm.status')}</span>
            <select
              className={inputSmClass}
              data-testid="wp-state"
              value={state}
              onChange={(event) => {
                setPage(0);
                setState(event.target.value);
              }}
            >
              <option value="">{l.all}</option>
              {Array.from(options).map((key) => (
                <option value={key} key={key}>
                  {describe(key)} · {(counts[key] ?? 0).toLocaleString(locale)}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>
      {error ? (
        <p role="alert" className={alertError}>
          {explain(error)}
        </p>
      ) : !report ? (
        <p className="px-4 pb-4 text-muted text-sm" role="status">
          {t('common.loading')}
        </p>
      ) : report.items.length === 0 ? (
        <p className="px-4 pb-4 text-muted text-sm">
          {job.status === 'running' ? w.pending : l.empty}
        </p>
      ) : (
        report.items.map((item, i) => <Result item={item} key={i} />)
      )}
      {report && (
        <Pagination page={page} count={Math.ceil(report.total / limit)} change={setPage} />
      )}
    </section>
  );
}
