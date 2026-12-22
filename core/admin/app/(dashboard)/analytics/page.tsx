'use client';

import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  Activity,
  Eye,
  Users,
  ChartColumn,
  Inbox,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Lightbulb,
  CalendarDays,
} from 'lucide-react';
import { analyticsQuery, analyticsView, maxWeek, periods, tabs } from '@/lib/analytics-view';
import { EditorReport, type Insights } from '@/components/analytics/EditorReport';
import { labels } from '@/components/analytics/labels';
import { apiFetch } from '@/lib/api';
import { richText, useI18n } from '@/lib/i18n';
import type { TFunction } from '@/lib/i18n';
import {
  alertError,
  btnSecondary,
  cardClass,
  cardTitleClass,
  pageTitleClass,
  pageDescriptionClass,
} from '@/components/ui';

interface Totals {
  pageviews: number;
  visitors: number;
}

interface Row {
  name: string;
  pageviews: number;
  visitors: number;
}

interface Summary {
  enabled: true;
  days: number;
  totals: Totals;
  previous: Totals;
  daily: Array<{ date: string } & Totals>;
  pages: Array<{ path: string; title: string } & Totals>;
  referrers: Row[];
  devices: Row[];
  browsers: Row[];
  searches: Array<{ query: string; searches: number; avg_results: number }>;
  searches_without_results: Array<{ query: string; searches: number }>;
}

type State =
  | { status: 'loading' }
  | { status: 'off' }
  | { status: 'error'; message: string }
  | { status: 'ready'; summary: Summary; live: Totals }
  | { status: 'report'; report: Insights };

const icons = { overview: ChartColumn, insights: Lightbulb, weekly: CalendarDays };

function change(current: number, previous: number): string | null {
  if (!previous) return null;
  const percent = Math.round(((current - previous) / previous) * 100);
  return `${percent > 0 ? '+' : ''}${percent}%`;
}

export default function AnalyticsPage() {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const view = analyticsView(useSearchParams());
  const { tab, days, week } = view;
  function navigate(next: Partial<typeof view>) {
    const params = analyticsQuery({ ...view, ...next });
    window.history.pushState(null, '', window.location.pathname + (params ? '?' + params : ''));
  }
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 print:hidden">
        <div>
          <h1 className={pageTitleClass}>{t('analytics.title')}</h1>
          <p className={pageDescriptionClass}>
            {tab === 'overview'
              ? t('analytics.subtitle')
              : tab === 'weekly'
                ? l.schedule
                : l.period}
          </p>
        </div>
        {tab === 'weekly' ? (
          <div className="flex gap-2">
            <button
              className={btnSecondary}
              data-testid="analytics-week-older"
              disabled={week === maxWeek}
              onClick={() => navigate({ week: week + 1 })}
            >
              <ChevronLeft size={16} aria-hidden className="rtl:rotate-180" />
              {t('common.previous')}
            </button>
            <button
              className={btnSecondary}
              data-testid="analytics-week-newer"
              disabled={!week}
              onClick={() => navigate({ week: week - 1 })}
            >
              {t('common.next')}
              <ChevronRight size={16} aria-hidden className="rtl:rotate-180" />
            </button>
          </div>
        ) : (
          <div
            className="grid grid-cols-4 w-full sm:w-auto gap-0.5 rounded-xl bg-surface-muted p-1 border border-border"
            role="group"
            aria-label={t('analytics.periodAria')}
          >
            {periods.map((period) => (
              <button
                key={period}
                onClick={() => days !== period && navigate({ days: period })}
                aria-pressed={days === period}
                className={
                  'px-0.5 sm:px-3 py-2 text-xs sm:text-sm rounded-lg font-semibold [overflow-wrap:anywhere] transition-colors ' +
                  (days === period
                    ? 'bg-surface text-primary shadow-sm'
                    : 'text-muted hover:text-foreground')
                }
              >
                {period === 1
                  ? tab === 'overview'
                    ? t('analytics.periodToday')
                    : l.yesterday
                  : t('analytics.periodDays', { count: period })}
              </button>
            ))}
          </div>
        )}
      </div>
      <nav
        aria-label={t('analytics.title')}
        className="flex gap-3 sm:gap-6 border-b border-border print:hidden"
      >
        {tabs.map((key) => {
          const Icon = icons[key];
          return (
            <button
              key={key}
              data-testid={'analytics-tab-' + key}
              aria-pressed={key === tab}
              onClick={() => key !== tab && navigate({ tab: key })}
              className={
                'flex items-center gap-2 -mb-px border-b-2 py-3 text-xs sm:text-sm font-semibold [overflow-wrap:anywhere] ' +
                (key === tab
                  ? 'border-primary text-primary'
                  : 'border-transparent text-muted hover:text-foreground')
              }
            >
              <Icon size={17} className="shrink-0 hidden sm:block" aria-hidden />
              {l[key]}
            </button>
          );
        })}
      </nav>
      <Results key={analyticsQuery(view)} {...view} />
    </div>
  );
}

function Results({ tab, days, week }: ReturnType<typeof analyticsView>) {
  const { t, locale } = useI18n();
  const [state, setState] = useState<State>({ status: 'loading' });
  const [retry, setRetry] = useState(0);
  const number = useMemo(() => new Intl.NumberFormat(locale), [locale]);

  useEffect(() => {
    const ctrl = new AbortController();
    const init = { signal: ctrl.signal };
    async function load() {
      setState({ status: 'loading' });
      try {
        const report =
          tab === 'weekly'
            ? 'weekly?weeks_ago=' + week
            : (tab === 'overview' ? 'summary' : 'insights') + '?days=' + days;
        const [summaryRes, liveRes] = await Promise.all([
          apiFetch('/api/analytics/' + report, init),
          tab === 'overview' ? apiFetch('/api/analytics/realtime?minutes=30', init) : null,
        ]);
        if (ctrl.signal.aborted) return;
        if (summaryRes.status === 403) {
          setState({ status: 'error', message: t('access.denied') });
          return;
        }
        if (summaryRes.status === 503) {
          setState({ status: 'error', message: t('analytics.dbUnreachable') });
          return;
        }
        if (!summaryRes.ok) {
          setState({
            status: 'error',
            message: t('analytics.loadError', { status: summaryRes.status }),
          });
          return;
        }
        const summary = await summaryRes.json();
        if (ctrl.signal.aborted) return;
        if (!summary.enabled) {
          setState({ status: 'off' });
          return;
        }
        if (tab !== 'overview') {
          setState({ status: 'report', report: summary });
          return;
        }
        const live = liveRes?.ok ? await liveRes.json() : { visitors: 0, pageviews: 0 };
        if (!ctrl.signal.aborted) setState({ status: 'ready', summary, live });
      } catch {
        if (!ctrl.signal.aborted)
          setState({ status: 'error', message: t('analytics.apiUnreachable') });
      }
    }
    void load();
    return () => ctrl.abort();
  }, [days, week, tab, t, retry]);

  return (
    <>
      {state.status === 'loading' && (
        <p role="status" className="text-muted">
          {t('analytics.loading')}
        </p>
      )}

      {state.status === 'error' && (
        <div
          className={alertError + ' flex flex-wrap items-center justify-between gap-3'}
          role="alert"
        >
          {state.message}
          <button className={btnSecondary} onClick={() => setRetry((n) => n + 1)}>
            <RefreshCw size={16} aria-hidden />
            {t('dashboard.refresh')}
          </button>
        </div>
      )}

      {state.status === 'off' && (
        <div className={`${cardClass} p-6 space-y-2`}>
          <p className="font-semibold text-foreground">{t('analytics.notSetup')}</p>
          <p className="text-foreground/80 text-sm">
            {richText(t('analytics.setupInstructions'), {
              cmd: (
                <code className="text-accent">sudo bash deploy/installers/setup-analytics.sh</code>
              ),
              host: <code className="text-accent">CLICKHOUSE_HOST</code>,
              envFile: <code className="text-accent">core/api/.env</code>,
            })}
          </p>
        </div>
      )}

      {state.status === 'ready' && (
        <Report key={days} summary={state.summary} live={state.live} t={t} number={number} />
      )}
      {state.status === 'report' && (
        <EditorReport report={state.report} weekly={tab === 'weekly'} />
      )}
    </>
  );
}

function Report({
  summary,
  live,
  t,
  number,
}: {
  summary: Summary;
  live: Totals;
  t: TFunction;
  number: Intl.NumberFormat;
}) {
  const [selected, setSelected] = useState(summary.daily.length - 1);
  const current = summary.daily[selected];
  const dayLabel = (day: Summary['daily'][number]) =>
    t('analytics.barTitle', {
      date: day.date,
      views: number.format(day.pageviews),
      visitors: number.format(day.visitors),
    });
  const peak = Math.max(1, ...summary.daily.map((day) => day.pageviews));
  return (
    <>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 lg:gap-4">
        <Card
          Icon={Eye}
          tone="bg-primary/10 text-primary"
          label={t('analytics.pageViews')}
          testid="analytics-page-views"
          value={summary.totals.pageviews}
          delta={change(summary.totals.pageviews, summary.previous.pageviews)}
          t={t}
          number={number}
        />
        <Card
          Icon={Users}
          tone="bg-accent/10 text-accent"
          label={t('analytics.visitors')}
          testid="analytics-visitors"
          value={summary.totals.visitors}
          delta={change(summary.totals.visitors, summary.previous.visitors)}
          t={t}
          number={number}
        />
        <Card
          Icon={Activity}
          tone="bg-success/10 text-success"
          wide
          label={t('analytics.visitorsLive')}
          testid="analytics-visitors-live"
          value={live.visitors}
          t={t}
          number={number}
        />
      </div>

      {summary.daily.length > 1 && (
        <section className={`${cardClass} p-4 sm:p-6`} aria-label={t('analytics.viewsByDay')}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className={`${cardTitleClass} flex items-center gap-2`}>
              <ChartColumn aria-hidden="true" className="size-5 text-primary shrink-0" />
              {t('analytics.viewsByDay')}
            </h3>
            <p aria-live="polite" className="text-xs sm:text-sm text-muted tabular-nums">
              {dayLabel(current)}
            </p>
          </div>
          <div className="relative mt-6 h-40 sm:h-48">
            <div aria-hidden="true" className="absolute inset-0 flex flex-col justify-between">
              {[0, 1, 2, 3, 4].map((line) => (
                <div key={line} className="border-t border-dashed border-border" />
              ))}
            </div>
            <div
              className="relative flex h-full"
              dir="ltr"
              role="group"
              aria-label={t('analytics.viewsByDay')}
            >
              {summary.daily.map((day, i) => (
                <button
                  key={day.date}
                  className="group flex flex-1 min-w-0 justify-center items-end focus-visible:ring-2 focus-visible:ring-primary rounded-md"
                  aria-label={dayLabel(day)}
                  aria-pressed={i === selected}
                  tabIndex={i === selected ? 0 : -1}
                  onClick={() => setSelected(i)}
                  onFocus={() => setSelected(i)}
                  onKeyDown={(event) => {
                    const step =
                      event.key === 'ArrowLeft' ? -1 : event.key === 'ArrowRight' ? 1 : 0;
                    if (!step) return;
                    event.preventDefault();
                    const next = event.currentTarget.parentElement?.children[i + step];
                    if (next instanceof HTMLButtonElement) next.focus();
                  }}
                  title={dayLabel(day)}
                >
                  <span
                    className={`w-4/5 max-w-14 rounded-t-md transition-colors ${i === selected ? 'bg-primary' : 'bg-primary/40 group-hover:bg-primary/75'}`}
                    style={{
                      height: `${day.pageviews ? Math.max(1, (day.pageviews / peak) * 100) : 0}%`,
                    }}
                  />
                </button>
              ))}
            </div>
          </div>
          <div dir="ltr" className="mt-2 flex justify-between text-xs tabular-nums text-muted">
            <span>{summary.daily[0].date}</span>
            <span>{summary.daily[summary.daily.length - 1].date}</span>
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Table
          title={t('analytics.topPages')}
          head={[t('analytics.colPage'), t('analytics.colViews'), t('analytics.colVisitors')]}
          rows={summary.pages.map((page) => [
            <span key="p" title={page.path}>
              <span className="text-foreground">{page.title || page.path}</span>
              <span className="block text-xs text-muted">{page.path}</span>
            </span>,
            number.format(page.pageviews),
            number.format(page.visitors),
          ])}
          t={t}
        />
        <Table
          title={t('analytics.referrers')}
          head={[t('analytics.colSite'), t('analytics.colViews'), t('analytics.colVisitors')]}
          empty={t('analytics.emptyReferrers')}
          rows={summary.referrers.map((row) => [
            row.name,
            number.format(row.pageviews),
            number.format(row.visitors),
          ])}
          t={t}
        />
        <Table
          title={t('analytics.devices')}
          head={[t('analytics.colDevice'), t('analytics.colViews'), t('analytics.colVisitors')]}
          rows={summary.devices.map((row) => [
            row.name,
            number.format(row.pageviews),
            number.format(row.visitors),
          ])}
          t={t}
        />
        <Table
          title={t('analytics.browsers')}
          head={[t('analytics.colBrowser'), t('analytics.colViews'), t('analytics.colVisitors')]}
          rows={summary.browsers.map((row) => [
            row.name,
            number.format(row.pageviews),
            number.format(row.visitors),
          ])}
          t={t}
        />
        <Table
          title={t('analytics.siteSearch')}
          head={[t('analytics.colQuery'), t('analytics.colSearches'), t('analytics.colResults')]}
          empty={t('analytics.emptySearches')}
          rows={summary.searches.map((row) => [
            row.query,
            number.format(row.searches),
            String(row.avg_results),
          ])}
          t={t}
        />
        <Table
          title={t('analytics.noResults')}
          head={[t('analytics.colQuery'), t('analytics.colSearches')]}
          empty={t('analytics.emptyNoResults')}
          rows={summary.searches_without_results.map((row) => [
            row.query,
            number.format(row.searches),
          ])}
          t={t}
        />
      </div>
    </>
  );
}

function Card({
  Icon,
  tone,
  wide,
  label,
  testid,
  value,
  delta,
  t,
  number,
}: {
  Icon: typeof Eye;
  tone: string;
  wide?: boolean;
  label: string;
  testid: string;
  value: number;
  delta?: string | null;
  t: TFunction;
  number: Intl.NumberFormat;
}) {
  return (
    <div
      className={`${cardClass} min-w-0 p-4 sm:p-5 ${wide ? 'col-span-2 lg:col-span-1 flex items-center justify-between gap-4 lg:block' : ''}`}
    >
      <div
        className={`flex gap-2 sm:gap-3 sm:min-h-10 ${wide ? 'items-center' : 'flex-col sm:flex-row items-start sm:items-center'}`}
      >
        <span
          className={`inline-flex size-9 items-center justify-center rounded-xl shrink-0 ${tone}`}
        >
          <Icon className="size-5" aria-hidden="true" />
        </span>
        <p className="text-sm font-medium text-muted [overflow-wrap:anywhere] min-h-10 sm:min-h-0">
          {label}
        </p>
      </div>
      <p
        className={`text-2xl sm:text-3xl tracking-tight tabular-nums font-bold text-foreground [overflow-wrap:anywhere] ${wide ? 'lg:mt-3' : 'mt-3'}`}
        data-testid={testid}
      >
        {number.format(value)}
      </p>
      {delta && (
        <p
          className={`mt-1 text-sm font-medium ${delta.startsWith('-') ? 'text-danger' : 'text-success'}`}
        >
          {t('analytics.vsPrevious', { delta })}
        </p>
      )}
    </div>
  );
}

function Table({
  title,
  head,
  rows,
  empty,
  t,
}: {
  title: string;
  head: string[];
  rows: React.ReactNode[][];
  empty?: string;
  t: TFunction;
}) {
  return (
    <section className={`${cardClass} min-w-0 p-4 sm:p-5`} aria-label={title}>
      <h3 className={`${cardTitleClass} mb-4`}>{title}</h3>
      {rows.length === 0 ? (
        <p className="flex gap-2 items-center rounded-xl bg-surface-muted p-4 text-sm text-muted">
          <Inbox aria-hidden="true" className="size-4 shrink-0" />
          {empty ?? t('analytics.emptyDefault')}
        </p>
      ) : (
        <table className="w-full text-sm tabular-nums [overflow-wrap:anywhere]">
          <thead>
            <tr className="text-start text-muted">
              {head.map((cell, i) => (
                <th
                  key={cell}
                  scope="col"
                  className={`pb-3 text-xs font-semibold ${i > 0 ? 'text-end ps-2' : 'text-start w-[44%]'}`}
                >
                  {cell}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, r) => (
              <tr key={r} className="border-t border-border/60">
                {row.map((cell, i) => (
                  <td
                    key={i}
                    className={`py-3 ${i > 0 ? 'text-end ps-2 font-medium text-foreground' : 'text-foreground/90'}`}
                  >
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
