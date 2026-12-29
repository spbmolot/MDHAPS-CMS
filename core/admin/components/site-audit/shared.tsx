'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { CheckCircle2, FileSearch, Network, RefreshCw, Search } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import {
  alertError,
  badgeWarning,
  btnSecondary,
  inputClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';
import { labels } from './labels';
import type { Scan } from './report';
import type { Effects } from './deletion';

export type Entry = {
  id: string;
  type: string;
  slug: string;
  title: string;
  status: 'published' | 'draft';
};
export type Ref = { locale: string; path: string; kind: 'link' | 'relation'; revision: boolean };
export type Neighbor = Entry & {
  references: Ref[];
  count: number;
  locales?: string[];
  working_copy?: boolean;
};
export type Impact = {
  root: Entry;
  deletion?: Effects;
  affected: (Neighbor & { via: string; via_title: string; depth: number })[];
  outgoing: Neighbor[];
  affected_total?: number;
  outgoing_total?: number;
  direct_total?: number;
};

export const edit = (row: Entry) =>
  '/content/edit?' + new URLSearchParams({ type: row.type, slug: row.slug });
export const map = (id: string) => '/dependencies?id=' + encodeURIComponent(id);

export function Title({
  graph = false,
  refresh,
  busy,
}: {
  graph?: boolean;
  refresh: () => void;
  busy: boolean;
}) {
  const { t, locale } = useI18n();
  return (
    <header className="flex items-start justify-between gap-4 flex-wrap">
      <div>
        <h1 className={pageTitleClass}>{t(graph ? 'nav.dependencies' : 'nav.seoAudit')}</h1>
        <p className={pageDescriptionClass + ' max-w-2xl'}>
          {graph ? labels[locale].mapIntro : labels[locale].intro}
        </p>
      </div>
      <div className="flex gap-2 flex-wrap">
        <Link href={graph ? '/audit' : '/dependencies'} className={btnSecondary}>
          {graph ? <FileSearch size={16} /> : <Network size={16} />}
          {t(graph ? 'nav.seoAudit' : 'nav.dependencies')}
        </Link>
        <button
          type="button"
          className={btnSecondary}
          onClick={refresh}
          disabled={busy}
          data-testid="audit-refresh"
          title={labels[locale].full}
          aria-label={t('dashboard.refresh')}
        >
          <RefreshCw
            size={16}
            aria-hidden
            className={busy ? 'motion-safe:animate-spin' : undefined}
          />
          {t('dashboard.refresh')}
        </button>
      </div>
    </header>
  );
}

export function ScanStatus({
  scan,
  previous = false,
  deleting = false,
}: {
  scan: Scan;
  previous?: boolean;
  deleting?: boolean;
}) {
  const { locale } = useI18n();
  const l = labels[locale];
  const n = new Intl.NumberFormat(locale).format;
  const timestamp = scan.updated_at ? (
    <time dateTime={scan.updated_at} className="text-xs tabular-nums">
      {new Date(scan.updated_at).toLocaleString(locale, {
        dateStyle: 'medium',
        timeStyle: 'short',
      })}
    </time>
  ) : null;
  if (scan.state === 'ready') {
    return (
      <div
        role="status"
        data-testid="audit-ready"
        className="flex flex-wrap items-center gap-2 text-sm text-muted"
      >
        <CheckCircle2 size={16} className="text-success" aria-hidden />
        {deleting ? l.deleteAgain : l.complete}
        {!deleting && timestamp}
      </div>
    );
  }
  const mode = scan.mode === 'incremental' ? l.incremental : l.full;
  const failed = scan.state === 'failed';
  return (
    <div
      data-testid={failed ? 'audit-failed' : 'audit-progress'}
      role={failed ? 'alert' : 'status'}
      className={
        failed ? alertError : 'rounded-xl border border-primary/25 bg-primary/5 p-4 text-sm'
      }
    >
      {failed ? (
        deleting ? (
          l.unknown
        ) : (
          l.failed
        )
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
            {mode}
            {scan.total > 0 && (
              <bdi dir="ltr" className="text-xs tabular-nums text-primary">
                {n(scan.processed)} / {n(scan.total)}
              </bdi>
            )}
          </div>
          <progress
            aria-label={mode}
            className="my-2 block h-1.5 w-full accent-primary"
            value={scan.total > 0 ? scan.processed : undefined}
            max={scan.total || 1}
          />
          <p className="text-muted">{deleting ? l.deleteWaiting : l.background}</p>
        </>
      )}
      {previous && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <span className={badgeWarning + ' !whitespace-normal'} data-testid="audit-previous">
            {l.previous}
          </span>
          {timestamp}
        </div>
      )}
    </div>
  );
}

export function Find({ change }: { change: (value: string) => void }) {
  const [value, set] = useState('');
  const { locale } = useI18n();
  useEffect(() => {
    const wait = setTimeout(() => change(value.trim()), 350);
    return () => clearTimeout(wait);
  }, [value, change]);
  return (
    <label className="relative block min-w-0 flex-1">
      <Search
        size={17}
        className="absolute top-1/2 -translate-y-1/2 start-3 text-muted"
        aria-hidden
      />
      <input
        type="search"
        data-testid="checks-find"
        maxLength={200}
        aria-label={labels[locale].search}
        placeholder={labels[locale].search}
        value={value}
        onChange={(ev) => set(ev.target.value)}
        className={inputClass + ' ps-10'}
      />
    </label>
  );
}

export function Waiting({ error }: { error?: boolean }) {
  const { locale, t } = useI18n();
  return error ? (
    <p className={alertError} role="alert">
      {labels[locale].error}
    </p>
  ) : (
    <p className="py-5 text-sm text-muted" role="status">
      {t('common.loading')}
    </p>
  );
}

export function Status({ entry }: { entry: Entry }) {
  const { t } = useI18n();
  return (
    <span className="text-xs text-muted inline-flex items-center gap-1.5">
      <span
        className={
          'size-1.5 rounded-full ' + (entry.status === 'published' ? 'bg-success' : 'bg-warning')
        }
        aria-hidden
      />
      {t(entry.status === 'published' ? 'common.published' : 'common.draft')}
    </span>
  );
}
