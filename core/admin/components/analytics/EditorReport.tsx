'use client';

import Link from 'next/link';
import {
  ArrowDown,
  ArrowUpRight,
  ClipboardList,
  ExternalLink,
  FileClock,
  Inbox,
  Languages,
  Lightbulb,
  LockKeyhole,
  Printer,
  SearchX,
  TrendingDown,
  Waypoints,
} from 'lucide-react';
import { interpolate, useI18n } from '@/lib/i18n';
import { previewSiteUrl } from '@/lib/preview';
import { btnSecondary, cardClass, cardTitleClass } from '@/components/ui';
import { centerLabels } from '@/components/translation-center/labels';
import { stateText, type State } from '@/components/translation-center/model';
import { labels as forms } from '@/components/forms/labels';
import { labels } from './labels';
import { formLabels, type FormWarning } from './formLabels';

const icons = {
  sources: Waypoints,
  declines: TrendingDown,
  gaps: SearchX,
  translations: Languages,
  updates: FileClock,
  funnel: ClipboardList,
};
type Kind = keyof typeof icons;
type Content = { path: string; content_type: string; slug: string; title: string; views: number };
type Funnel = {
  slug: string;
  version: number;
  locale?: string;
  incomplete?: boolean;
  unmatched?: number;
  abandoned?: number;
  opens: number;
  started: number;
  submits: number;
  pending: number;
  fields: { field: string; stops: number }[];
};

export type Insights = {
  start: string;
  end: string;
  generated_at: string;
  archived: boolean;
  history: 'full' | 'current' | 'expired';
  views: number;
  previous_views: number;
  sources: { path: string; opens: number; submits: number }[];
  declines: { path: string; title: string; views: number; previous: number }[];
  gaps: { query: string; locale: string; searches: number }[];
  funnel: Funnel[];
  form_warnings?: FormWarning[];
  updates: (Content & { age_days: number })[];
  translations: (Content & {
    content_id: string;
    locale: string;
    state: Exclude<State, 'published'>;
  })[];
  recommendations: { kind: Kind; index: number }[];
  can_content: boolean;
  can_translate: boolean;
  can_forms: boolean;
};

type Finding = {
  name: string;
  detail?: string;
  facts: React.ReactNode;
  value: string;
  url?: string;
  target?: string;
  funnel?: Funnel;
};

// Paths come from public beacons. Never trust them as link destinations.
function siteLink(path: string) {
  if (
    !/^\/(?!\/)/.test(path) ||
    /[?#\\\s]/.test(path) ||
    Array.from(path).some((c) => c.charCodeAt(0) < 32)
  )
    return;
  try {
    const site = new URL(previewSiteUrl());
    const url = new URL(path, site);
    if (
      !/^https?:$/.test(site.protocol) ||
      site.origin !== url.origin ||
      url.pathname.startsWith('//')
    )
      return;
    return url.href;
  } catch {
    return;
  }
}

function Meter({ value, max, muted = false }: { value: number; max: number; muted?: boolean }) {
  return (
    <div className="h-1.5 rounded-full bg-surface-muted overflow-hidden" aria-hidden>
      <div
        className={'h-full rounded-full ' + (muted ? 'bg-muted/50' : 'bg-primary')}
        style={{ width: Math.min(100, (100 * value) / Math.max(1, max)) + '%' }}
      />
    </div>
  );
}

function Title({ item }: { item: Finding }) {
  const name = <bdi>{item.name}</bdi>;
  const style = 'text-primary underline-offset-4 hover:underline';
  if (item.target)
    return (
      <Link className={style} prefetch={false} href={item.target}>
        {name}
        <ArrowUpRight className="inline ms-1 rtl:-rotate-90 print:hidden" size={15} aria-hidden />
      </Link>
    );
  if (item.url)
    return (
      <a className={style} href={item.url} target="_blank" rel="noopener noreferrer">
        {name}
        <ExternalLink className="inline ms-1 print:hidden" size={13} aria-hidden />
      </a>
    );
  return name;
}

function Steps({ form }: { form: Funnel }) {
  const { locale } = useI18n();
  const l = labels[locale];
  const number = new Intl.NumberFormat(locale).format;
  const copy = formLabels[locale];
  const stages = [
    [l.opens, form.opens],
    [l.started, form.started],
    [l.submits, form.submits],
    [copy.abandoned, form.abandoned],
  ] as const;
  const peak = Math.max(...form.fields.map((item) => item.stops), 1);
  return (
    <div className="mt-3 space-y-3">
      {form.incomplete && (
        <p className="text-xs text-muted">
          {copy.incomplete}
          {!!form.unmatched && ' · ' + copy.unpaired + ' ' + number(form.unmatched)}
        </p>
      )}
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {stages.map(([label, value]) => (
          <div key={label} className="flex flex-col">
            <dt className="text-muted text-xs">{label}</dt>
            <dd className="mt-auto text-lg font-semibold">
              {form.opens && value != null ? (
                <>
                  {number(value)}
                  <Meter value={value} max={form.opens} />
                </>
              ) : (
                '—'
              )}
            </dd>
          </div>
        ))}
      </dl>
      {form.pending > 0 && (
        <p className="text-xs text-muted">
          {l.pending} · {number(form.pending)}
        </p>
      )}
      {!!form.fields.length && (
        <div className="rounded-xl bg-surface-muted/60 p-3 space-y-2">
          <p className="text-xs font-medium text-muted">{l.last}</p>
          {form.fields.map(({ field, stops }) => (
            <div
              key={field}
              className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] gap-3 items-center"
            >
              <bdi>{field}</bdi>
              <Meter value={stops} max={peak} muted />
              <strong>{number(stops)}</strong>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function reportRange(locale: string, start: string, end: string) {
  return new Intl.DateTimeFormat(locale, {
    timeZone: 'UTC',
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  }).formatRange(new Date(start), new Date(end));
}

export function EditorReport({ report: r, weekly }: { report: Insights; weekly: boolean }) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const number = new Intl.NumberFormat(locale).format;
  const percent = new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 })
    .format;
  if (r.history === 'expired') {
    return (
      <section className={cardClass + ' p-6'} data-testid="analytics-report">
        <h2 className={cardTitleClass}>{reportRange(locale, r.start, r.end)}</h2>
        <p role="status" className="mt-2 text-muted">
          {l.expired}
        </p>
      </section>
    );
  }
  const views = (n: number) => t('analytics.colViews') + ' · ' + number(n);
  const rate = (row: { submits: number; opens: number }) =>
    row.opens ? percent(row.submits / row.opens) : '—';
  const warnings = r.form_warnings ?? ['legacy'];
  const partialSources = warnings.some((key) => ['legacy', 'pending', 'unmatched'].includes(key));
  const name = (row: Funnel) =>
    row.slug + ' · v' + number(row.version) + ' · ' + (row.locale?.toUpperCase() || '—');
  function builder(row: Funnel) {
    if (!r.can_forms) return;
    const query = new URLSearchParams({ builder: row.slug, version: String(row.version) });
    if (row.locale) query.set('locale', row.locale);
    if (row.fields[0]) query.set('field', row.fields[0].field);
    return '/forms?' + query;
  }
  const rows: Record<Kind, Finding[]> = {
    sources: r.sources.map((row) => ({
      name: row.path || l.direct,
      url: siteLink(row.path),
      facts: (
        <>
          {l.opens} {number(row.opens)} · {l.submits} {number(row.submits)}
        </>
      ),
      value: partialSources ? '—' : rate(row),
    })),
    declines: r.declines.map((row) => ({
      name: row.title || row.path,
      detail: row.title ? row.path : undefined,
      url: siteLink(row.path),
      facts: (
        <>
          {t('analytics.colViews')} ·{' '}
          <bdi dir="ltr">
            {number(row.previous)} → {number(row.views)}
          </bdi>
        </>
      ),
      value: row.previous ? percent((row.views - row.previous) / row.previous) : '—',
    })),
    gaps: r.gaps.map((row) => ({
      name: '“' + row.query + '”',
      detail: row.locale,
      facts: t('analytics.noResults'),
      value: number(row.searches),
    })),
    updates: r.updates.map((row) => ({
      name: row.title || row.path,
      target: '/content/edit?' + new URLSearchParams({ type: row.content_type, slug: row.slug }),
      facts: views(row.views),
      value: interpolate(l.age, { days: number(row.age_days) }),
    })),
    translations: r.translations.map((row) => ({
      name: row.title || row.path,
      detail: row.locale,
      target:
        '/translations?' + new URLSearchParams({ content_id: row.content_id, locale: row.locale }),
      facts: views(row.views),
      value: stateText(row.state, centerLabels[locale], t),
    })),
    funnel: r.funnel.map((row) => ({
      name: name(row),
      target: builder(row),
      facts: row.fields.length
        ? l.last + ' · ' + row.fields[0].field + ' × ' + number(row.fields[0].stops)
        : '',
      value: row.incomplete || !row.locale ? '—' : rate(row),
      funnel: row,
    })),
  };
  const headings = { ...l, gaps: t('analytics.noResults') };
  const hints: Partial<Record<Kind, string>> = {
    sources: l.attribution,
    declines: l.threshold,
    translations: l.locale,
    updates: l.stale,
    funnel: l.timeout,
  };
  const kinds = Object.keys(icons) as Kind[];
  const peak = Math.max(r.views, r.previous_views);
  const from = Date.parse(r.start);
  const to = Date.parse(r.end);
  const iso = (ts: number) => new Date(ts).toISOString().slice(0, 10);
  const previous = reportRange(locale, iso(from - (to - from) - 86400000), iso(from - 86400000));
  const range = reportRange(locale, r.start, r.end);
  const generated = new Intl.DateTimeFormat(locale, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'UTC',
  }).format(new Date(r.generated_at));
  const periods = [
    { range, value: r.views },
    ...(r.history === 'current' ? [] : [{ range: previous, value: r.previous_views }]),
  ];
  const absent = !peak && !kinds.some((kind) => rows[kind].length);
  return (
    <div
      data-testid="analytics-report"
      data-archived={r.archived}
      className="analytics-report space-y-4 tabular-nums [overflow-wrap:anywhere]"
    >
      <section className={cardClass + ' p-4 sm:p-6'}>
        <header className="flex flex-wrap gap-4 items-center justify-between">
          <div>
            <p className="text-sm font-medium text-muted">
              {weekly ? l.weekly : l.insights} · {r.archived ? l.archive : l.generated} {generated}{' '}
              UTC
            </p>
            <h2 aria-live="polite" className="mt-1 text-xl sm:text-2xl font-bold tracking-tight">
              {range}
            </h2>
          </div>
          <button
            className={btnSecondary + ' print:hidden'}
            data-testid="analytics-print"
            onClick={() => window.print()}
          >
            <Printer size={16} aria-hidden />
            {l.print}
          </button>
        </header>
        {r.history === 'current' && (
          <p role="status" className="mt-2 text-sm text-muted">
            {l.noComparison}
          </p>
        )}
        {!!warnings.length && (
          <div
            role="status"
            data-testid="analytics-form-coverage"
            className="mt-4 rounded-xl bg-surface-muted p-3 text-sm"
          >
            <strong>
              {l.funnel} · {formLabels[locale].incomplete}
            </strong>
            <ul className="mt-1 space-y-1 text-muted">
              {warnings.map((key) => (
                <li key={key}>{formLabels[locale][key]}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="mt-5 grid sm:grid-cols-[auto_1fr] gap-x-8 gap-y-4 items-center border-t border-border pt-4">
          <div>
            <div className="text-sm font-medium text-muted">{t('analytics.pageViews')}</div>
            <div className="flex flex-wrap items-baseline gap-3">
              <span className="text-3xl font-bold tracking-tight">{number(r.views)}</span>
              {r.previous_views > 0 && (
                <bdi
                  className={
                    'text-sm font-semibold ' +
                    (r.views < r.previous_views ? 'text-danger' : 'text-success')
                  }
                >
                  {r.views > r.previous_views ? '+' : ''}
                  {percent((r.views - r.previous_views) / r.previous_views)}
                </bdi>
              )}
            </div>
          </div>
          <div className="space-y-2">
            {periods.map(({ range, value }, i) => (
              <div
                key={range}
                className="grid grid-cols-[1.4fr_1fr_auto] sm:grid-cols-[minmax(10rem,auto)_1fr_auto] items-center text-xs gap-3"
              >
                <span className="text-muted">{range}</span>
                <Meter value={value} max={peak} muted={i === 1} />
                <span className="min-w-10 text-end font-semibold">{number(value)}</span>
              </div>
            ))}
          </div>
        </div>
      </section>
      <section data-testid="analytics-recommendations" className={cardClass + ' p-4 sm:p-6'}>
        <h2 className={cardTitleClass + ' flex items-center gap-2'}>
          <Lightbulb size={19} className="text-primary" aria-hidden />
          {l.priorities}
        </h2>
        {r.recommendations.length ? (
          <ol className="mt-4 grid gap-2 xl:grid-cols-2">
            {r.recommendations.map(({ kind, index }, i) => {
              const item = rows[kind]?.[index];
              if (!item) return null;
              const target = kind === 'funnel' || kind === 'translations' ? item.target : undefined;
              const Arrow = target ? ArrowUpRight : ArrowDown;
              return (
                <li key={kind + index}>
                  <Link
                    prefetch={false}
                    href={target || '#finding-' + kind + '-' + index}
                    data-testid={'analytics-recommendation-' + kind}
                    className="flex h-full items-start gap-3 rounded-xl bg-surface-muted/60 p-3 text-sm transition-colors hover:bg-primary/10"
                  >
                    <span
                      aria-hidden
                      className="inline-grid size-7 shrink-0 place-items-center rounded-lg bg-primary/10 font-semibold text-primary"
                    >
                      {number(i + 1)}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="font-semibold">{l.actions[kind]}</div>
                      <div className="mt-1">
                        <bdi>{item.name}</bdi>
                        {item.detail && (
                          <span className="text-muted">
                            {' '}
                            · <bdi>{item.detail}</bdi>
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-xs text-muted">
                        {item.facts}
                        {!item.funnel && (
                          <>
                            {' '}
                            · <bdi>{item.value}</bdi>
                          </>
                        )}
                      </p>
                    </div>
                    <Arrow
                      size={15}
                      className="shrink-0 mt-1 text-primary print:hidden"
                      aria-hidden
                    />
                  </Link>
                </li>
              );
            })}
          </ol>
        ) : (
          <p className="mt-3 text-sm text-muted">
            {absent ? t('analytics.emptyDefault') : l.quiet}
          </p>
        )}
      </section>
      <div className="grid gap-4 xl:grid-cols-2 items-start">
        {kinds.map((kind) => {
          const Icon = icons[kind];
          const restricted =
            (kind === 'updates' && !r.can_content) || (kind === 'translations' && !r.can_translate);
          const Empty = restricted ? LockKeyhole : Inbox;
          return (
            <section
              key={kind}
              data-testid={'analytics-' + kind}
              aria-label={headings[kind]}
              className={cardClass + ' min-w-0 p-4 sm:p-5 text-sm'}
            >
              <h3 className={cardTitleClass + ' flex gap-2 items-center'}>
                <Icon size={18} aria-hidden className="text-primary shrink-0" />
                {headings[kind]}
              </h3>
              {hints[kind] && !restricted && (
                <p className="mt-1 text-xs leading-5 text-muted">{hints[kind]}</p>
              )}
              {restricted || !rows[kind].length ? (
                <p className="mt-3 flex items-center gap-2 rounded-lg bg-surface-muted p-3 text-muted">
                  <Empty aria-hidden size={15} className="shrink-0" />
                  {restricted ? t('access.denied') : t('analytics.emptyDefault')}
                </p>
              ) : (
                <ul className="mt-2 divide-y divide-border">
                  {rows[kind].map((item, index) => (
                    <li
                      key={index}
                      id={'finding-' + kind + '-' + index}
                      tabIndex={-1}
                      className="scroll-mt-24 py-3 last:pb-1 target:bg-primary/5 target:ring-4 target:ring-primary/5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="font-medium">
                            <Title item={item} />
                            {item.detail && (
                              <bdi className="ms-2 text-xs text-muted">{item.detail}</bdi>
                            )}
                          </p>
                          {!item.funnel && kind !== 'gaps' && (
                            <p className="text-xs text-muted mt-1">{item.facts}</p>
                          )}
                        </div>
                        <span
                          className={
                            'max-w-[45%] text-end font-semibold shrink-0 ' +
                            (kind === 'declines' ? 'text-danger' : 'text-foreground')
                          }
                        >
                          {item.funnel && (
                            <span className="text-xs text-muted me-1 font-normal">
                              {forms[locale].rate}
                            </span>
                          )}
                          {kind === 'gaps' && (
                            <span className="sr-only">{t('analytics.colSearches')} </span>
                          )}
                          <bdi>{item.value}</bdi>
                        </span>
                      </div>
                      {item.funnel && <Steps form={item.funnel} />}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
