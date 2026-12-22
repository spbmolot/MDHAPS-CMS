'use client';

import { useEffect, useState, type ReactNode } from 'react';
import Link from 'next/link';
import {
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  Clock3,
  FileText,
  Image as ImageIcon,
  LayoutTemplate,
  ListChecks,
  PenLine,
  Plus,
  RefreshCw,
  Upload,
  Users,
  Webhook,
  type LucideIcon,
} from 'lucide-react';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import { workspaceLabels } from '@/lib/i18n/workspace';
import { Flight } from '@/components/EditorialArt';
import {
  alertWarning,
  badgeMuted,
  badgeSuccess,
  btnPrimary,
  cardClass,
  cardTitleClass,
  pageTitleClass,
} from '@/components/ui';

interface Totals {
  content: { total: number; published: number; drafts: number };
  users: { total: number; active: number };
  media: { total: number };
}

interface Entry {
  id: string;
  updated_at: string;
  status: string;
  content_type_id: string;
  slug: string;
  fields: { title?: unknown };
  version: number;
}

interface Snapshot {
  summary?: Totals;
  entries?: { items: Entry[]; total: number; month: number; days: number[] };
  media?: { total: number };
  hooks?: { items: { is_active: boolean; failure_count: number }[]; total: number };
  health?: { database: string; redis: string; meilisearch: string };
  refreshed: Date;
  incomplete: boolean;
}

const tiles = {
  accent: 'bg-primary/10 text-primary',
  teal: 'bg-success/10 text-success',
  peach: 'bg-warning/10 text-warning',
  blue: 'bg-sky-500/10 text-sky-700 dark:text-sky-300',
};

function Metric({
  icon: Icon,
  label,
  tone,
  count,
  children,
  testId,
  href,
}: {
  icon: LucideIcon;
  label: string;
  tone: keyof typeof tiles;
  count: number;
  children?: ReactNode;
  testId?: string;
  href?: string;
}) {
  const body = (
    <>
      <div className="flex items-center gap-2.5">
        <div
          className={`hidden size-9 shrink-0 place-items-center rounded-[11px] min-[480px]:grid ${tiles[tone]}`}
        >
          <Icon size={18} />
        </div>
        <div className="min-w-0 text-[13px] font-medium leading-snug text-muted [overflow-wrap:anywhere]">
          {label}
        </div>
        {href && (
          <ArrowUpRight
            className="ms-auto hidden shrink-0 text-muted/70 group-hover:text-primary sm:block"
            size={16}
          />
        )}
      </div>
      <div
        className="mt-3 text-[1.8rem] font-bold leading-tight tracking-tight tabular-nums"
        data-testid={testId}
      >
        {count}
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-2 text-xs leading-relaxed text-muted">
        {children}
      </div>
    </>
  );
  const base = `${cardClass} p-4 sm:p-5`;
  return href ? (
    <Link href={href} className={`${base} group transition-colors hover:border-primary/50`}>
      {body}
    </Link>
  ) : (
    <section className={base}>{body}</section>
  );
}

function Landscape() {
  return (
    <svg
      className="absolute bottom-0 end-0 hidden h-full max-w-[54%] sm:block rtl:-scale-x-100"
      viewBox="0 0 490 190"
      aria-hidden="true"
      fill="none"
      preserveAspectRatio="xMaxYMax slice"
    >
      <circle cx="355" cy="105" r="75" stroke="var(--brand-light)" strokeOpacity=".5" />
      <circle cx="355" cy="105" r="59" fill="#ffd29b" />
      <path d="M216 145q95-58 166-32t120-7v90H112Z" fill="var(--brand-light)" />
      <path d="M80 190q83-84 183-55t240-32v96H80Z" fill="var(--brand)" />
      <path d="M134 190c92-71 181 4 233-50 34-35 84-55 148-63v132Z" fill="var(--brand-mid)" />
      <path
        d="M454 190c-48-39-116-53-181-44-64 8-128-32-188 12 160-15 178 44 239 38"
        fill="var(--brand-mid)"
      />
      <path d="M411 190q19-37 95-65v73Z" fill="var(--brand-ink)" />
      <path d="M0 191Q74 148 165 178t135-4q63-29 114 18Z" fill="var(--brand-ink)" />
      <path
        d="M261 111c-52-19-75-63-105-32s50 54 29-6c-8-23-44-24-85-1"
        stroke="var(--brand-mid)"
        strokeWidth="1.7"
        strokeDasharray="5 5"
        strokeLinecap="round"
        transform="translate(324 0) scale(-1 1)"
      />
      <path d="M346 94q20-15 41-9 19-23 45-4 21-8 39 13" fill="#fff" fillOpacity=".65" />
      <path
        d="M429 147q-22 1 0-84 22 85 0 84M452 146q-14 0 0-58 13 58 0 58M102 175q-17 1 0-58 18 59 0 58"
        fill="var(--brand-ink)"
      />
      <path d="M429 134v35m23-35v28m-350 2v17" stroke="var(--brand-ink)" strokeWidth="3" />
      <path
        d="M144 43v14m-7-7h14M334 14v16m-8-8h16M78 82v14m-7-7h14"
        stroke="var(--brand)"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <g transform="translate(194 27) rotate(-6 60 40) scale(.95)">
        <Flight />
      </g>
    </svg>
  );
}

// SQLite can return UTC datetimes without an explicit offset.
function timestamp(value: string) {
  return new Date(/(Z|[+-]\d\d:\d\d)$/i.test(value) ? value : value + 'Z');
}

function activityUrl(now: Date) {
  // Express local calendar boundaries in UTC, including 23- and 25-hour days.
  const start = new Date(now.getFullYear(), now.getMonth(), 1);
  const days = Array.from(
    { length: 8 },
    (_, i) => new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6 + i)
  );
  const params = new URLSearchParams();
  for (const d of [start, ...days]) params.append('boundary', d.toISOString());
  return '/api/admin/activity?' + params;
}

function weekFor(entries: Snapshot['entries'], date: Date, locale: string) {
  const format = new Intl.DateTimeFormat(locale, { weekday: 'short' });
  const days = Array.from({ length: 7 }, (_, i) => {
    const day = new Date(date.getFullYear(), date.getMonth(), date.getDate() - 6 + i);
    return {
      day: format.format(day),
      date: day.toLocaleDateString(locale),
      count: entries?.days[i] ?? 0,
    };
  });
  return {
    days,
    month: entries?.month ?? 0,
    week: days.reduce((sum, d) => sum + d.count, 0),
    peak: Math.max(1, ...days.map((d) => d.count)),
  };
}

export default function DashboardPage() {
  const { t, locale } = useI18n();
  const labels = workspaceLabels(locale);
  const { can, canVisit, canCreate, canUpload } = useAccess();
  const content = canVisit('/content');
  const media = canVisit('/media');
  const stats = can('dashboard:read');
  const webhooks = can('webhooks:manage');
  const [snapshot, setSnapshot] = useState<Snapshot>();
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let current = true;
    let incomplete = false;
    async function get<T>(path: string, enabled = true): Promise<T | undefined> {
      if (!enabled) return;
      try {
        const response = await apiFetch(path);
        if (!response.ok) throw new Error();
        return await response.json();
      } catch {
        incomplete = true;
        return;
      }
    }
    async function load() {
      setLoading(true);
      const refreshed = new Date();
      const [summary, entries, hooks, health, files] = await Promise.all([
        get<Totals>('/api/admin/stats', stats),
        get<Snapshot['entries']>(activityUrl(refreshed), content),
        get<Snapshot['hooks']>('/api/webhooks?limit=100', webhooks),
        get<Snapshot['health']>('/api/health'),
        get<Snapshot['media']>('/api/media?limit=1', media && !stats),
      ]);
      if (current) {
        setSnapshot({
          summary,
          entries,
          hooks,
          health,
          media: files,
          refreshed,
          incomplete,
        });
        setLoading(false);
      }
    }
    void load();
    return () => {
      current = false;
    };
  }, [stats, content, webhooks, media, refresh]);

  const summary = stats ? snapshot?.summary : undefined;
  const entries = content ? snapshot?.entries : undefined;
  const hooks = webhooks ? snapshot?.hooks : undefined;
  const health = snapshot?.health;
  const files = summary?.media ?? (media ? snapshot?.media : undefined);
  const refreshTime = snapshot?.refreshed ?? new Date();
  const daily = weekFor(entries, refreshTime, locale);
  const recent = entries?.items;
  const failed = hooks?.items.filter((h) => h.failure_count > 0).length ?? 0;
  const times = new Intl.DateTimeFormat(locale, {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  });
  const actions = [
    ...(canCreate
      ? [
          {
            href: '/content/new?type=page',
            label: labels.newPage,
            icon: LayoutTemplate,
          },
        ]
      : []),
    ...(canUpload && media
      ? [{ href: '/media', label: t('dashboard.uploadMedia'), icon: Upload }]
      : []),
    ...(can('content_types:manage')
      ? [{ href: '/settings/content-types', label: t('dashboard.contentTypes'), icon: ListChecks }]
      : []),
    ...(webhooks
      ? [{ href: '/settings/webhooks/new', label: t('dashboard.addWebhook'), icon: Webhook }]
      : []),
  ];
  const statuses = health
    ? [
        { key: t('dashboard.apiServer'), ok: true, label: t('dashboard.online') },
        {
          key: t('dashboard.database'),
          ok: health.database === 'healthy',
          label: health.database === 'healthy' ? t('dashboard.healthy') : t('dashboard.degraded'),
        },
        ...[
          { key: t('dashboard.redisCache'), state: health.redis },
          { key: t('dashboard.search'), state: health.meilisearch },
        ].map(({ key, state }) => ({
          key,
          ok: state === 'connected',
          label:
            state === 'disabled'
              ? t('dashboard.disabled')
              : state === 'connected'
                ? t('dashboard.connected')
                : t('dashboard.disconnected'),
        })),
      ]
    : [];
  return (
    <div className="space-y-5" aria-busy={loading}>
      <section className="relative isolate overflow-hidden rounded-[22px] bg-[var(--brand-pale)] px-5 py-6 sm:px-8 sm:py-7 dark:bg-[color-mix(in_srgb,var(--brand)_14%,var(--surface))]">
        <Landscape />
        <div className="relative sm:max-w-[52%]">
          <div className="mb-2 text-[13px] font-medium text-[color:var(--brand-ink)] dark:text-[color:var(--brand-light)] first-letter:uppercase">
            {refreshTime.toLocaleDateString(locale, {
              weekday: 'long',
              day: 'numeric',
              month: 'long',
              year: 'numeric',
            })}
          </div>
          <h1 className={pageTitleClass}>{t('dashboard.title')}</h1>
          <div className="mt-5 flex flex-wrap items-center gap-2">
            {canCreate && (
              <Link href="/content/new?type=post" className={btnPrimary}>
                <Plus size={17} />
                {t('dashboard.createContent')}
              </Link>
            )}
            <button
              type="button"
              className="inline-flex h-10 items-center gap-2 rounded-[10px] bg-surface/80 px-3 text-sm font-medium hover:bg-surface disabled:opacity-60"
              onClick={() => setRefresh((v) => v + 1)}
              disabled={loading}
              title={t('dashboard.refresh')}
              aria-label={t('dashboard.refresh')}
            >
              <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
              {!canCreate && t('dashboard.refresh')}
            </button>
          </div>
        </div>
      </section>
      {!snapshot && (
        <div role="status" className="grid grid-cols-2 gap-4 xl:grid-cols-4">
          <span className="sr-only">{t('dashboard.loading')}</span>
          {[1, 2, 3, 4].map((key) => (
            <div key={key} className={`${cardClass} h-36 motion-safe:animate-pulse`} />
          ))}
        </div>
      )}
      {snapshot?.incomplete && (
        <p role="alert" className={alertWarning}>
          {labels.incomplete}
        </p>
      )}
      {(summary || entries || files || hooks) && (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-[repeat(auto-fit,minmax(190px,1fr))]">
          {(summary || entries) && (
            <Metric
              label={summary ? t('dashboard.totalContent') : labels.posts}
              tone="accent"
              icon={FileText}
              count={summary?.content.total ?? entries!.total}
              testId="dashboard-content-total"
              href={content ? '/content' : undefined}
            >
              {summary ? (
                <>
                  <span className="text-success">
                    {t('dashboard.publishedCount', { count: summary.content.published })}
                  </span>
                  <span>{t('dashboard.draftsCount', { count: summary.content.drafts })}</span>
                </>
              ) : (
                t('dashboard.viewAll')
              )}
            </Metric>
          )}
          {files && (
            <Metric
              label={t('dashboard.mediaFiles')}
              tone="teal"
              icon={ImageIcon}
              count={files.total}
              testId="dashboard-media-total"
              href={media ? '/media' : undefined}
            >
              {media && t('dashboard.openLibrary')}
            </Metric>
          )}
          {summary && (
            <Metric
              label={t('users.totalUsers')}
              tone="blue"
              icon={Users}
              count={summary.users.total}
              testId="dashboard-users-total"
              href={canVisit('/users') ? '/users' : undefined}
            >
              {t('dashboard.activeCount', { count: summary.users.active })}
            </Metric>
          )}
          {hooks && (
            <Metric
              label={t('dashboard.webhooks')}
              tone="peach"
              icon={Webhook}
              count={hooks.total}
              href="/settings/webhooks"
            >
              {hooks.items.length === hooks.total && (
                <>
                  <span>
                    {t('dashboard.activeCount', {
                      count: hooks.items.filter((h) => h.is_active).length,
                    })}
                  </span>
                  {failed > 0 && (
                    <span className="text-danger">
                      {t('dashboard.failingCount', { count: failed })}
                    </span>
                  )}
                </>
              )}
            </Metric>
          )}
        </div>
      )}
      {snapshot && (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.9fr)_minmax(285px,1fr)]">
          {entries && recent && (
            <section className={`${cardClass} min-w-0`}>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border p-5 sm:px-6">
                <h2 className={cardTitleClass}>{t('dashboard.recentChanges')}</h2>
                <Link
                  className="text-[13px] font-medium text-primary hover:underline"
                  href="/content?type=post"
                >
                  {t('dashboard.viewAll')}
                </Link>
              </div>
              {recent.length > 0 ? (
                <ul className="divide-y divide-border">
                  {recent.map((item) => (
                    <li key={item.id}>
                      <Link
                        href={`/content/edit?type=post&slug=${encodeURIComponent(item.slug)}`}
                        className="group flex min-w-0 items-center gap-3 px-4 py-4 transition-colors hover:bg-surface-muted/70 sm:gap-4 sm:px-6"
                      >
                        <div className="grid size-10 shrink-0 place-items-center rounded-xl border border-border bg-background text-muted">
                          {item.status === 'published' ? (
                            <FileText size={18} />
                          ) : (
                            <PenLine size={18} />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-sm font-semibold group-hover:text-primary">
                            {(typeof item.fields?.title === 'string' && item.fields.title) ||
                              item.slug}
                          </div>
                          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
                            <time dateTime={item.updated_at}>
                              {times.format(timestamp(item.updated_at))}
                            </time>
                            {can('versions:read') && <span>· &nbsp;v{item.version}</span>}
                          </div>
                        </div>
                        <span className={item.status === 'published' ? badgeSuccess : badgeMuted}>
                          <span className="me-0.5 size-1.5 rounded-full bg-current" />
                          {item.status === 'published' ? t('common.published') : t('common.draft')}
                        </span>
                        <ChevronRight
                          size={16}
                          className="hidden shrink-0 text-muted/75 sm:block rtl:rotate-180"
                        />
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="px-6 py-12 text-center text-sm text-muted">
                  {t('dashboard.noRecentChanges')}
                </p>
              )}
              <footer className="flex flex-wrap items-center gap-2 p-5 text-xs text-muted sm:px-6">
                <Clock3 size={14} /> {t('dashboard.lastUpdated')}{' '}
                {refreshTime.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' })}
                {can('versions:read') && (
                  <span className="ms-1">
                    {t('dashboard.versions')} ·{' '}
                    {recent.reduce((sum, item) => sum + item.version, 0)}
                  </span>
                )}
                <span className="ms-auto">
                  {labels.posts} · {entries.items.length} / {entries.total}
                </span>
              </footer>
            </section>
          )}
          <div className="space-y-5">
            {entries && (
              <section className={`${cardClass} p-5 sm:p-6`}>
                <h2 className={cardTitleClass}>{labels.activity}</h2>
                <div className="mt-4 flex items-baseline justify-between gap-2">
                  <span className="text-2xl font-bold tabular-nums">{daily.week}</span>
                  <span className="text-xs text-muted">{labels.week}</span>
                </div>
                <ol className="my-4 grid grid-cols-7 gap-2" aria-label={labels.updated}>
                  {daily.days.map(({ date, day, count }) => (
                    <li
                      key={date}
                      title={date + ' · ' + count}
                      className="flex flex-col items-center gap-2 text-[11px] text-muted"
                    >
                      <span className="sr-only">
                        {date} · {count}
                      </span>
                      <span
                        aria-hidden
                        className="flex h-20 w-full max-w-7 items-end overflow-hidden rounded-md bg-surface-muted"
                      >
                        <span
                          className="w-full rounded-md bg-primary"
                          style={{ height: (count / daily.peak) * 100 + '%' }}
                        />
                      </span>
                      <span aria-hidden>{day}</span>
                    </li>
                  ))}
                </ol>
                <div className="flex flex-wrap justify-between gap-1.5 border-t border-border pt-4 text-xs text-muted">
                  <span>
                    {t('dashboard.today')}{' '}
                    <b className="ms-1 text-foreground">{daily.days[6].count}</b>
                  </span>
                  <span>
                    {t('dashboard.thisMonth')}{' '}
                    <b data-testid="activity-month" className="ms-1 text-foreground">
                      {daily.month}
                    </b>
                  </span>
                </div>
              </section>
            )}
            {actions.length > 0 && (
              <section className={`${cardClass} p-5 sm:p-6`}>
                <h2 className={cardTitleClass}>{t('dashboard.quickActions')}</h2>
                <div className="mt-3 space-y-1">
                  {actions.map(({ href, label, icon: Icon }) => (
                    <Link
                      key={href}
                      href={href}
                      className="group flex items-center gap-3 rounded-lg py-2 text-sm font-medium hover:text-primary"
                    >
                      <Icon size={17} className="shrink-0 text-primary" />
                      {label}
                      <ArrowRight
                        size={15}
                        className="ms-auto shrink-0 text-muted group-hover:text-primary rtl:rotate-180"
                      />
                    </Link>
                  ))}
                </div>
              </section>
            )}
          </div>
          {statuses.length > 0 && (
            <section className={`${cardClass} px-5 py-5 sm:px-6 xl:col-span-2`}>
              <h2 className={cardTitleClass}>{t('dashboard.systemStatus')}</h2>
              <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
                {statuses.map((status) => (
                  <div
                    key={status.key}
                    className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm"
                  >
                    <dt>{status.key}</dt>
                    <dd className={status.ok ? badgeSuccess : badgeMuted}>{status.label}</dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
