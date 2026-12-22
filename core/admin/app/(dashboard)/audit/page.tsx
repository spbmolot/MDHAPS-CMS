'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowUpRight,
  CheckCircle2,
  Heading,
  Languages,
  Link2,
  Network,
  SearchCheck,
} from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { btnSecondary, cardClass, checkboxClass, inputSmClass } from '@/components/ui';
import { centerLabels } from '@/components/translation-center/labels';
import { stateText, type State } from '@/components/translation-center/model';
import { labels } from '@/components/site-audit/labels';
import { useReport } from '@/components/site-audit/report';
import {
  edit,
  Find,
  map,
  ScanStatus,
  Status,
  Title,
  Waiting,
  type Entry,
} from '@/components/site-audit/shared';

const groups = { links: Link2, metadata: SearchCheck, headings: Heading, languages: Languages };
type Group = keyof typeof groups;
type Issue = {
  entry: Entry;
  group: Group;
  locale: string;
  code: keyof typeof labels.en | State;
  path: string;
  detail: string;
};
type Result = {
  counts: Record<Group, number>;
  checked: number;
  flagged: number;
  total: number;
  limit: number;
  languages: string[];
  issues: Issue[];
};

export default function SiteAudit() {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const n = new Intl.NumberFormat(locale).format;
  const [revision, refresh] = useState(0);
  const [criteria, setCriteria] = useState({
    group: '',
    q: '',
    language: '',
    published: false,
    page: 1,
  });
  const { group, q, language, published, page } = criteria;
  const params = new URLSearchParams({ q, published: String(published), page: String(page) });
  if (group) params.set('group', group);
  if (language) params.set('locale', language);
  const { result: r, error, scan, busy } = useReport<Result>('?' + params, revision);
  const update = useCallback(
    (filter: Partial<typeof criteria>) => setCriteria((old) => ({ ...old, page: 1, ...filter })),
    []
  );
  const find = useCallback((q: string) => update({ q }), [update]);
  const pages = r ? Math.max(1, Math.ceil(r.total / r.limit)) : 1;
  useEffect(() => {
    if (r && !busy && page > pages) update({ page: pages });
  }, [r, busy, page, pages, update]);
  return (
    <div className="space-y-5">
      <Title busy={busy} refresh={() => refresh(revision + 1)} />
      {scan && <ScanStatus scan={scan} previous={!!r} />}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
        {(Object.keys(groups) as Group[]).map((key) => {
          const Icon = groups[key];
          const active = key === group;
          return (
            <button
              key={key}
              aria-pressed={active}
              data-testid={'audit-' + key}
              className={
                cardClass +
                ' min-w-0 p-3 sm:p-4 text-start transition-colors hover:border-primary/60 ' +
                (active ? 'ring-2 ring-primary !border-transparent' : '')
              }
              onClick={() => update({ group: active ? '' : key })}
            >
              <span className="flex justify-between gap-1 items-center">
                <span className="min-w-0 text-muted font-medium text-sm [overflow-wrap:anywhere]">
                  {l[key]}
                </span>
                <span
                  className={
                    'p-2 rounded-xl ' +
                    (active ? 'bg-primary text-primary-foreground' : 'bg-primary/10 text-primary')
                  }
                >
                  <Icon size={17} />
                </span>
              </span>
              <span className="block text-xl sm:text-3xl font-bold tracking-tight tabular-nums">
                {r ? n(r.counts[key]) : '—'}
              </span>
            </button>
          );
        })}
      </div>
      <section className={cardClass + ' overflow-hidden'}>
        <div className="flex flex-col sm:flex-row sm:items-center gap-3 p-4">
          <Find change={find} />
          <select
            aria-label={t('common.language')}
            className={inputSmClass + ' sm:!w-auto'}
            value={language}
            onChange={(e) => update({ language: e.target.value })}
          >
            <option value="">
              {l.languages} · {l.all}
            </option>
            {(r?.languages ?? (language ? [language] : [])).map((code) => (
              <option key={code} value={code}>
                {code.toUpperCase()}
              </option>
            ))}
          </select>
          <label className="flex gap-2 items-center text-sm">
            <input
              type="checkbox"
              className={checkboxClass}
              checked={published}
              onChange={(e) => update({ published: e.target.checked })}
            />
            {t('common.published')}
          </label>
        </div>
        {!r ? (
          scan ? null : (
            <div className="px-4">
              <Waiting error={error} />
            </div>
          )
        ) : (
          <>
            <div className="flex gap-3 justify-between items-center flex-wrap bg-surface-muted/70 text-sm px-4 py-3 border-y border-border">
              <h2 className="font-semibold">
                {l.issues} · {n(r.total)}
              </h2>
              <span className="text-muted text-xs">
                {l.checked} {n(r.checked)} · {l.affected} {n(r.flagged)}
              </span>
            </div>
            <div className="divide-y divide-border" data-testid="audit-findings">
              {!r.issues.length && (
                <p className="flex gap-2 justify-center p-8 items-center text-muted">
                  {r.checked > 0 && <CheckCircle2 className="text-success" size={20} />}
                  {r.checked ? l.clear : l.noResults}
                </p>
              )}
              {r.issues.map(({ entry, group: category, code, detail, path, locale: lang }, i) => {
                const Icon = groups[category];
                const destination = lang
                  ? '/translations?' + new URLSearchParams({ content_id: entry.id, locale: lang })
                  : edit(entry);
                const issue =
                  category === 'languages'
                    ? stateText(code as State, centerLabels[locale], t)
                    : l[code as keyof typeof l];
                return (
                  <article
                    key={i}
                    data-testid={'issue-' + code}
                    className="p-4 grid grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)_auto] gap-3 items-center hover:bg-surface-muted/40 [overflow-wrap:anywhere]"
                  >
                    <div>
                      <Link
                        className="font-semibold text-primary text-sm hover:underline"
                        href={destination}
                        prefetch={false}
                      >
                        <bdi>{entry.title}</bdi> <ArrowUpRight className="inline" size={14} />
                      </Link>
                      <div className="flex gap-2 mt-1 items-center flex-wrap text-xs text-muted">
                        <bdi dir="ltr">
                          {entry.type} / {entry.slug}
                        </bdi>
                        <Status entry={entry} />
                        {lang && (
                          <bdi className="rounded bg-primary/10 text-primary px-1.5 uppercase">
                            {lang}
                          </bdi>
                        )}
                      </div>
                    </div>
                    <div className="flex items-start gap-2 row-start-2 col-span-2 md:col-span-1 md:row-start-auto">
                      <Icon
                        className={
                          'mt-0.5 shrink-0 ' + (category === 'links' ? 'text-danger' : 'text-muted')
                        }
                        size={16}
                      />
                      <div className="text-sm">
                        {issue}
                        {(path || detail) && (
                          <div className="mt-1 text-xs text-muted">
                            <bdi dir="ltr">{[path, detail].filter(Boolean).join(' · ')}</bdi>
                          </div>
                        )}
                      </div>
                    </div>
                    <Link
                      href={map(entry.id)}
                      prefetch={false}
                      title={t('nav.dependencies')}
                      aria-label={t('nav.dependencies')}
                      className="p-2 rounded-lg bg-surface-muted hover:bg-primary/10 text-primary"
                    >
                      <Network size={17} />
                    </Link>
                  </article>
                );
              })}
            </div>
            {pages > 1 && (
              <div className="p-4 border-t border-border flex flex-wrap gap-3 justify-between items-center text-sm">
                <button
                  type="button"
                  className={btnSecondary}
                  disabled={page <= 1}
                  onClick={() => update({ page: page - 1 })}
                >
                  {t('common.previous')}
                </button>
                {t('common.pageOf', { page, total: pages })}
                <button
                  type="button"
                  className={btnSecondary}
                  disabled={page >= pages}
                  onClick={() => update({ page: page + 1 })}
                >
                  {t('common.next')}
                </button>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
