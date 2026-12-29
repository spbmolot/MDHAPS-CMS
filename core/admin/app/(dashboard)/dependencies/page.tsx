'use client';

import { Suspense, useCallback, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import {
  ArrowLeft,
  ArrowUpRight,
  Check,
  ChevronRight,
  FileText,
  GitFork,
  Network,
} from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { btnSecondary, cardClass } from '@/components/ui';
import { labels } from '@/components/site-audit/labels';
import { useReport } from '@/components/site-audit/report';
import { DeletionDetails } from '@/components/site-audit/deletion';
import {
  edit,
  Find,
  map,
  ScanStatus,
  Status,
  Title,
  Waiting,
  type Entry,
  type Impact,
  type Neighbor,
} from '@/components/site-audit/shared';

function Connection({ row, via }: { row: Neighbor; via?: Pick<Entry, 'id' | 'title'> }) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  return (
    <article
      className="relative px-4 py-3.5 [overflow-wrap:anywhere]"
      data-testid={'edge-' + row.id}
    >
      <div className="flex items-start gap-3 justify-between">
        <div>
          <Link
            href={map(row.id)}
            className="text-sm text-primary font-semibold hover:underline"
            prefetch={false}
          >
            <bdi>{row.title}</bdi> <ChevronRight size={14} className="inline rtl:rotate-180" />
          </Link>
          <div className="flex flex-wrap gap-2 items-center text-xs text-muted mt-0.5">
            <bdi dir="ltr">
              {row.type} / {row.slug}
            </bdi>{' '}
            <Status entry={row} />
          </div>
        </div>
        <Link
          href={edit(row)}
          prefetch={false}
          title={t('common.edit')}
          aria-label={t('common.edit')}
          className="p-2 rounded-lg bg-surface-muted hover:bg-primary/10 hover:text-primary"
        >
          <ArrowUpRight size={16} />
        </Link>
      </div>
      {via && (
        <div className="flex gap-1.5 items-center mt-2 text-xs text-muted">
          <ArrowLeft size={13} className="rtl:rotate-180" />
          <Link href={map(via.id)} className="hover:underline" prefetch={false}>
            {via.title}
          </Link>
        </div>
      )}
      <div className="flex flex-wrap gap-1.5 mt-2">
        {row.references.map((ref, i) => (
          <span key={i} className="rounded-md px-2 py-1 text-xs bg-surface-muted text-muted">
            {ref.revision && l.revision + ' · '}
            {ref.locale && ref.locale.toUpperCase() + ' · '}
            {l[ref.kind]} ·{' '}
            <bdi dir="ltr" className="font-mono">
              {ref.path}
            </bdi>
          </span>
        ))}
        {row.count > row.references.length && (
          <span className="text-xs text-muted">+{row.count - row.references.length}</span>
        )}
      </div>
    </article>
  );
}

type Pager = { page: number; change: (page: number) => void };
function Pages({ page, change, total, limit }: Pager & { total: number; limit: number }) {
  const { t } = useI18n();
  const pages = Math.max(1, Math.ceil(total / limit));
  if (pages === 1 && page === 1) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border p-2 text-xs">
      <button
        type="button"
        className={btnSecondary}
        disabled={page === 1}
        onClick={() => change(Math.min(pages, page - 1))}
      >
        {t('common.previous')}
      </button>
      {t('common.pageOf', { page, total: pages })}
      <button
        type="button"
        className={btnSecondary}
        disabled={page >= pages}
        onClick={() => change(page + 1)}
      >
        {t('common.next')}
      </button>
    </div>
  );
}

const PAGE_SIZE = 20;

function Graph({
  result,
  formsPage,
  setForms,
  incomingPage,
  outgoingPage,
  setIncoming,
  setOutgoing,
}: {
  result: Impact;
  formsPage: number;
  setForms: (page: number) => void;
  incomingPage: number;
  outgoingPage: number;
  setIncoming: Pager['change'];
  setOutgoing: Pager['change'];
}) {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const n = new Intl.NumberFormat(locale).format;
  const { root, affected, outgoing } = result;
  const direct = affected.filter((row) => row.depth === 1);
  const indirect = affected.filter((row) => row.depth > 1);
  const affectedCount = result.affected_total ?? affected.length;
  const outgoingCount = result.outgoing_total ?? outgoing.length;
  const directCount = result.direct_total ?? direct.length;
  return (
    <section className="min-w-0" data-testid="dependency-map">
      <div className={cardClass + ' border-primary/40 overflow-hidden'}>
        <div className="flex gap-3 items-center px-5 py-5 flex-wrap bg-primary/5">
          <span className="rounded-xl bg-primary/10 text-primary p-3">
            <Network size={22} />
          </span>
          <div className="flex-1 min-w-32 [overflow-wrap:anywhere]">
            <p className="text-muted text-xs font-medium">{l.selected}</p>
            <h2 className="text-xl font-bold">
              <bdi>{root.title}</bdi>
            </h2>
            <div className="text-xs text-muted flex gap-2 mt-1 flex-wrap">
              <bdi dir="ltr">
                {root.type} / {root.slug}
              </bdi>{' '}
              <Status entry={root} />
            </div>
          </div>
          <Link href={edit(root)} className={btnSecondary}>
            {t('common.edit')} <ArrowUpRight size={15} />
          </Link>
        </div>
        {result.deletion && (
          <>
            <DeletionDetails effects={result.deletion} locale={locale} />
            <Pages
              total={result.deletion.forms_total}
              page={formsPage}
              change={setForms}
              limit={PAGE_SIZE}
            />
          </>
        )}
        <div className="grid grid-cols-3 divide-x rtl:divide-x-reverse divide-border border-t border-border">
          {[
            [l.direct, directCount],
            [l.indirect, affectedCount - directCount],
            [l.outgoing, outgoingCount],
          ].map(([label, value]) => (
            <div key={label} className="px-3 py-3 text-center [overflow-wrap:anywhere]">
              <strong className="text-lg sm:text-2xl font-semibold tabular-nums block">
                {n(Number(value))}
              </strong>
              <span className="text-xs text-muted">{label}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="grid grid-cols-1 xl:grid-cols-2 xl:gap-x-4 items-start">
        {[
          {
            label: l.affected,
            rows: affected,
            incoming: true,
            total: affectedCount,
            page: incomingPage,
            change: setIncoming,
          },
          {
            label: l.outgoing,
            rows: outgoing,
            incoming: false,
            total: outgoingCount,
            page: outgoingPage,
            change: setOutgoing,
          },
        ].map(({ label, rows, incoming, total, page, change }) => (
          <section
            key={label}
            data-testid={incoming ? 'impact-incoming' : 'impact-outgoing'}
            className="min-w-0"
          >
            <div className="h-6 w-px bg-border-strong mx-auto" />
            <div className={cardClass + ' overflow-hidden'}>
              <h3 className="px-4 py-3 text-sm font-semibold bg-surface-muted/70 flex items-center gap-2">
                <GitFork size={16} className="text-primary" />
                {label} · {n(total)}
              </h3>
              {incoming && affectedCount > directCount ? (
                [
                  { title: l.direct, rows: direct, total: directCount },
                  { title: l.indirect, rows: indirect, total: affectedCount - directCount },
                ]
                  .filter((part) => part.rows.length)
                  .map((part) => (
                    <div key={part.title}>
                      <div className="bg-primary/5 px-4 py-2 text-primary text-xs font-semibold">
                        {part.title} · {n(part.total)}
                      </div>
                      <div className="divide-y divide-border">
                        {part.rows.map((row) => (
                          <Connection
                            key={row.id}
                            row={row}
                            via={row.depth > 1 ? { id: row.via, title: row.via_title } : undefined}
                          />
                        ))}
                      </div>
                    </div>
                  ))
              ) : (
                <div className="divide-y divide-border">
                  {rows.map((row) => (
                    <Connection key={row.id} row={row} />
                  ))}
                  {!rows.length && (
                    <div className="text-sm text-muted p-5">{incoming ? l.none : l.noResults}</div>
                  )}
                </div>
              )}
              <Pages total={total} page={page} change={change} limit={PAGE_SIZE} />
            </div>
          </section>
        ))}
      </div>
    </section>
  );
}

function Explorer() {
  const { locale } = useI18n();
  const id = useSearchParams().get('id');
  const [q, search] = useState('');
  const [page, setPage] = useState(1);
  const find = useCallback((value: string) => {
    setPage(1);
    search(value);
  }, []);
  const [revision, refresh] = useState(0);
  const catalog = useReport<{ total: number; items: Entry[] }>(
    '/catalog?q=' + encodeURIComponent(q) + '&page=' + page,
    revision
  );
  const active = id || catalog.result?.items[0]?.id;
  const [position, setPosition] = useState({ id: '', incoming: 1, outgoing: 1, forms: 1 });
  const pages =
    active === position.id ? position : { id: active || '', incoming: 1, outgoing: 1, forms: 1 };
  const params = new URLSearchParams({
    limit: String(PAGE_SIZE),
    forms_page: String(pages.forms),
    incoming_page: String(pages.incoming),
    outgoing_page: String(pages.outgoing),
  });
  const graph = useReport<Impact>(
    active ? '/impact/' + encodeURIComponent(active) + '?' + params : '',
    revision
  );
  return (
    <div className="space-y-5">
      <Title graph busy={graph.busy || catalog.busy} refresh={() => refresh(revision + 1)} />
      {graph.scan && <ScanStatus scan={graph.scan} previous={!!graph.result} />}
      <div className="grid grid-cols-1 lg:grid-cols-[minmax(15rem,26%)_minmax(0,1fr)] gap-5 items-start">
        <aside className={cardClass + ' min-w-0 overflow-hidden'}>
          <div className="p-3">
            <Find change={find} />
          </div>
          <div className="max-h-44 lg:max-h-[65vh] overflow-y-auto border-t border-border p-2">
            {!catalog.result ? (
              <Waiting error={catalog.error} />
            ) : (
              catalog.result.items.map((row) => (
                <Link
                  href={map(row.id)}
                  key={row.id}
                  prefetch={false}
                  scroll={false}
                  aria-current={row.id === active ? 'page' : undefined}
                  className={
                    'flex items-center gap-2.5 p-3 rounded-xl text-sm ' +
                    (row.id === active ? 'bg-primary/10 text-primary' : 'hover:bg-surface-muted')
                  }
                >
                  <FileText size={16} className="shrink-0" />
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold truncate">{row.title}</div>
                    <div dir="ltr" className="truncate text-xs text-muted mt-0.5">
                      {row.type} / {row.slug}
                    </div>
                  </div>
                  {row.id === active && <Check size={15} className="shrink-0" />}
                </Link>
              ))
            )}
            {catalog.result?.total === 0 && (
              <p className="text-sm text-muted p-3">{labels[locale].noResults}</p>
            )}
          </div>
          {catalog.result && (
            <Pages total={catalog.result.total} page={page} change={setPage} limit={60} />
          )}
        </aside>
        {graph.result ? (
          <Graph
            result={graph.result}
            formsPage={pages.forms}
            setForms={(forms) => setPosition({ ...pages, forms })}
            incomingPage={pages.incoming}
            outgoingPage={pages.outgoing}
            setIncoming={(incoming) => setPosition({ ...pages, incoming })}
            setOutgoing={(outgoing) => setPosition({ ...pages, outgoing })}
          />
        ) : active && !graph.scan ? (
          <Waiting error={graph.error} />
        ) : null}
      </div>
    </div>
  );
}

export default function Dependencies() {
  return (
    <Suspense>
      <Explorer />
    </Suspense>
  );
}
