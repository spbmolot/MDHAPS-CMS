'use client';

import { useEffect, useState } from 'react';
import { Activity, RefreshCw } from 'lucide-react';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import { useI18n, type I18nKey } from '@/lib/i18n';
import {
  alertError,
  alertSuccess,
  alertWarning,
  badgeMuted,
  badgeSuccess,
  badgeWarning,
  btnSmSecondary,
  cardClass,
} from './ui';

interface Queue {
  enabled?: boolean;
  pending: number;
  running: number;
  retrying: number;
  oldest_seconds: number;
}

interface Snapshot {
  redis: boolean;
  meilisearch: boolean;
  search_enabled?: boolean;
  last_backup_at: string | null;
  scheduler_lag_seconds: number;
  jobs: Record<'search' | 'theme', Queue>;
  webhooks: { pending: number; retrying: number; failed: number };
}

type Notice = { message: I18nKey; count?: number; style: 'success' | 'warning' | 'error' };

const endpoint = '/api/health/operations';
const actions = {
  retry: endpoint + '/retry',
  reindex: endpoint + '/reindex',
  cache: '/api/revalidate/all',
};

async function submit(action: keyof typeof actions): Promise<Notice> {
  const response = await apiFetch(actions[action], {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}',
  });
  const data = await response.json().catch(() => null);
  if (action === 'cache') {
    if (response.status === 503) return { message: 'operations.notConfigured', style: 'warning' };
    if (response.status === 502 && data?.detail?.queued)
      return { message: 'operations.cacheQueued', style: 'warning' };
    if (response.ok && data?.revalidated?.includes('/') && !data.failed?.length)
      return { message: 'operations.cacheUpdated', style: 'success' };
  }
  if (response.ok && action === 'retry' && typeof data?.scheduled === 'number')
    return { message: 'operations.scheduled', count: data.scheduled, style: 'success' };
  if (response.ok && action === 'reindex' && data?.queued)
    return { message: 'operations.indexQueued', style: 'success' };
  return { message: 'operations.failedAction', style: 'error' };
}

function Stat({
  label,
  value,
  warning = false,
}: {
  label: string;
  value: string | number;
  warning?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-2 text-sm">
      <dt className="text-muted">{label}</dt>
      <dd className={`font-medium tabular-nums ${warning ? 'text-warning' : 'text-foreground'}`}>
        {value}
      </dd>
    </div>
  );
}

export default function SiteOperations() {
  const { can } = useAccess();
  const { t, locale } = useI18n();
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [busy, setBusy] = useState(true);
  const [notice, setNotice] = useState<Notice | null>(null);

  const seconds = (value: number) =>
    new Intl.NumberFormat(locale, {
      style: 'unit',
      unit: 'second',
      unitDisplay: 'short',
      maximumFractionDigits: 0,
    }).format(value);

  async function refresh(signal?: AbortSignal) {
    try {
      const response = await apiFetch(endpoint, { cache: 'no-store', signal });
      const data = response.ok ? await response.json() : null;
      if (!signal?.aborted) setSnapshot(data);
    } catch {
      if (!signal?.aborted) setSnapshot(null);
    } finally {
      if (!signal?.aborted) setBusy(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    return () => controller.abort();
  }, []);

  async function run(action?: keyof typeof actions) {
    if (busy || (action === 'reindex' && !confirm(t('operations.confirmReindex')))) return;
    setBusy(true);
    setNotice(null);
    try {
      if (action) setNotice(await submit(action));
    } catch {
      setNotice({ message: 'operations.failedAction', style: 'error' });
    } finally {
      await refresh();
    }
  }

  return (
    <section
      data-testid="site-operations"
      aria-busy={busy}
      className={`${cardClass} space-y-4 p-4 sm:p-6`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-foreground">
          <Activity aria-hidden className="h-5 w-5 text-primary" />
          {t('dashboard.systemStatus')}
        </h2>
        <button type="button" disabled={busy} className={btnSmSecondary} onClick={() => void run()}>
          <RefreshCw aria-hidden className={`h-4 w-4 ${busy ? 'animate-spin' : ''}`} />
          {t('dashboard.refresh')}
        </button>
      </div>
      {!snapshot ? (
        busy ? (
          <p className="text-sm text-muted">{t('common.loading')}</p>
        ) : (
          <p role="alert" className={alertError}>
            {t('operations.loadError')}
          </p>
        )
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            {(['redis', 'meilisearch'] as const).map((name) => {
              const disabled = name === 'meilisearch' && snapshot.search_enabled === false;
              return (
                <span
                  key={name}
                  data-testid={`service-${name}`}
                  className={disabled ? badgeMuted : snapshot[name] ? badgeSuccess : badgeWarning}
                >
                  {name === 'redis' ? 'Redis' : 'Meilisearch'} ·{' '}
                  {disabled
                    ? t('dashboard.disabled')
                    : snapshot[name]
                      ? t('dashboard.connected')
                      : t('dashboard.disconnected')}
                </span>
              );
            })}
          </div>
          <dl className="space-y-1">
            <Stat
              label={t('operations.backup')}
              value={
                snapshot.last_backup_at
                  ? new Date(snapshot.last_backup_at).toLocaleString(locale, {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    })
                  : t('operations.noBackup')
              }
            />
            <Stat
              label={t('operations.lag')}
              value={seconds(snapshot.scheduler_lag_seconds)}
              warning={snapshot.scheduler_lag_seconds > 0}
            />
          </dl>
          <div className="grid gap-3 sm:grid-cols-3">
            {(['search', 'theme'] as const).map((name) => {
              const q = snapshot.jobs[name];
              return (
                <div
                  key={name}
                  data-testid={`jobs-${name}`}
                  className="rounded-lg border border-border p-3"
                >
                  <h3 className="mb-2 font-medium text-foreground">
                    {name === 'search' ? t('dashboard.search') : t('operations.theme')}
                    {q.enabled === false && (
                      <span className={badgeMuted}>{t('dashboard.disabled')}</span>
                    )}
                  </h3>
                  <dl className="space-y-1">
                    <Stat label={t('operations.outstanding')} value={q.pending} />
                    <Stat label={t('operations.running')} value={q.running} />
                    <Stat
                      label={t('operations.errors')}
                      value={q.retrying}
                      warning={q.enabled !== false && q.retrying > 0}
                    />
                    <Stat
                      label={t('operations.oldest')}
                      value={q.pending > 0 ? seconds(q.oldest_seconds) : '—'}
                    />
                  </dl>
                </div>
              );
            })}
            <div className="rounded-lg border border-border p-3" data-testid="jobs-webhooks">
              <h3 className="mb-2 font-medium text-foreground">{t('webhooks.title')}</h3>
              <dl className="space-y-1">
                <Stat label={t('operations.waiting')} value={snapshot.webhooks.pending} />
                <Stat
                  label={t('operations.retrying')}
                  value={snapshot.webhooks.retrying}
                  warning={snapshot.webhooks.retrying > 0}
                />
                <Stat
                  label={t('operations.failed')}
                  value={snapshot.webhooks.failed}
                  warning={snapshot.webhooks.failed > 0}
                />
              </dl>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {can('settings:manage') && (
              <>
                <button
                  type="button"
                  data-testid="retry-jobs"
                  className={btnSmSecondary}
                  disabled={busy}
                  onClick={() => void run('retry')}
                >
                  {t('operations.retry')}
                </button>
                <button
                  type="button"
                  data-testid="reindex"
                  className={btnSmSecondary}
                  disabled={busy || snapshot.search_enabled === false}
                  onClick={() => void run('reindex')}
                >
                  {t('settings.rebuildIndex')}
                </button>
              </>
            )}
            {can('cache:revalidate') && (
              <button
                type="button"
                data-testid="refresh-pages"
                className={btnSmSecondary}
                disabled={busy || snapshot.jobs.theme.enabled === false}
                onClick={() => void run('cache')}
              >
                {t('settings.clearCache')}
              </button>
            )}
          </div>
        </>
      )}
      {notice && (
        <p
          role={notice.style === 'success' ? 'status' : 'alert'}
          className={
            notice.style === 'success'
              ? alertSuccess
              : notice.style === 'warning'
                ? alertWarning
                : alertError
          }
        >
          {t(notice.message, { count: notice.count ?? 0 })}
        </p>
      )}
    </section>
  );
}
