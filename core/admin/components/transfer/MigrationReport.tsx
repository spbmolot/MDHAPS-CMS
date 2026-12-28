'use client';

import Link from 'next/link';
import { useState } from 'react';
import { ArrowUpRight, CheckCircle2, Download, FileText, RotateCcw } from 'lucide-react';

import { btnSecondary, btnSmSecondary, cardClass, cardTitleClass } from '@/components/ui';

import { useTools } from './client';
import { report, type Created, type Entry } from './migration';

type ReportProps = { rows: Entry[]; saved: Created[]; media: Record<string, string> };

export function ReportDownloads({ rows, saved, media }: ReportProps) {
  const { l } = useTools();
  function download(format: 'csv' | 'json') {
    const text = report(rows, saved, media, format);
    const blob = new Blob([text], {
      type: format === 'json' ? 'application/json' : 'text/csv;charset=utf-8',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'mdhaps-migration.' + format;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
      <span>{l.download}</span>
      {(['csv', 'json'] as const).map((format) => (
        <button
          key={format}
          type="button"
          className={btnSmSecondary}
          aria-label={l.download + ' ' + format.toUpperCase()}
          data-testid={'transfer-' + format}
          onClick={() => download(format)}
        >
          <Download size={14} aria-hidden="true" />
          {format.toUpperCase()}
        </button>
      ))}
    </div>
  );
}

export function Pagination({
  page,
  count,
  change,
}: {
  page: number;
  count: number;
  change: (value: number) => void;
}) {
  const { t } = useTools();
  if (count < 2) return null;
  return (
    <div className="flex flex-wrap gap-3 items-center justify-center border-t border-border p-4 text-sm text-muted">
      <button
        type="button"
        disabled={!page}
        className={btnSmSecondary}
        onClick={() => change(page - 1)}
      >
        {t('common.previous')}
      </button>
      <span role="status">{t('common.pageOf', { page: page + 1, total: count })}</span>
      <button
        type="button"
        disabled={page >= count - 1}
        className={btnSmSecondary}
        onClick={() => change(page + 1)}
      >
        {t('common.next')}
      </button>
    </div>
  );
}

export function DraftLink({ type, slug }: { type: string; slug: string }) {
  return (
    <Link
      prefetch={false}
      href={'/content/edit?' + new URLSearchParams({ type, slug })}
      className="inline-flex max-w-full items-center gap-1.5 text-sm text-primary hover:underline"
    >
      <FileText size={15} className="shrink-0" aria-hidden="true" />
      <bdi dir="ltr" className="min-w-0 [overflow-wrap:anywhere]">
        {type}/{slug}
      </bdi>
      <ArrowUpRight size={15} className="shrink-0" aria-hidden="true" />
    </Link>
  );
}

export default function MigrationReport({
  rows,
  saved,
  media,
  restart,
}: ReportProps & { restart: () => void }) {
  const { l } = useTools();
  const [page, setPage] = useState(0);
  const items = new Map(rows.map(({ item }) => [item.index, item]));
  return (
    <section className={cardClass + ' min-w-0'} data-testid="transfer-complete">
      <header className="flex flex-wrap items-center justify-between gap-4 p-5 sm:p-6">
        <div className="min-w-0 space-y-2">
          <h2 role="status" className={cardTitleClass + ' flex items-center gap-2'}>
            <CheckCircle2 size={20} className="shrink-0 text-success" aria-hidden="true" />
            {l.done} · {saved.length}
          </h2>
          <p className="text-sm text-muted">{l.reportHint}</p>
          <ReportDownloads rows={rows} saved={saved} media={media} />
        </div>
        <button
          className={btnSecondary}
          type="button"
          data-testid="transfer-restart"
          onClick={restart}
        >
          <RotateCcw size={16} aria-hidden="true" />
          {l.restart}
        </button>
      </header>
      {saved.slice(page * 30, page * 30 + 30).map((draft) => {
        const item = items.get(draft.index);
        return (
          <article
            key={draft.id}
            className="grid gap-2 border-t border-border p-4 sm:grid-cols-2 sm:px-6 text-sm [overflow-wrap:anywhere]"
          >
            <div>
              <h3 className="font-semibold" dir="auto">
                {item?.fields?.title}
              </h3>
              {draft.source_url && (
                <p className="text-muted">
                  {l.oldUrl} · <bdi dir="ltr">{draft.source_url}</bdi>
                </p>
              )}
            </div>
            <div>
              <DraftLink type={draft.type} slug={draft.slug} />
              <p className="text-muted">
                {draft.target_url ? (
                  <>
                    {l.newUrl} · <bdi dir="ltr">{draft.target_url}</bdi>
                  </>
                ) : (
                  l.theme
                )}
              </p>
            </div>
          </article>
        );
      })}
      <Pagination page={page} count={Math.ceil(saved.length / 30)} change={setPage} />
    </section>
  );
}
