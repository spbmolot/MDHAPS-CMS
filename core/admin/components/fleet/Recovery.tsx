'use client';

import { CircleCheck, DatabaseBackup, Globe2, LoaderCircle, ShieldAlert } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { alertWarning, btnSecondary, cardTitleClass } from '@/components/ui';
import type { PanelProps } from './Operations';
import { labels } from './labels';
import { rolloutLabels } from './rolloutLabels';
import { operationName } from './rolloutMessages';
import { canRun, displayTime, sitePath, type Site } from './types';
import { request } from './useFleet';

export function Reconcile({ site, state }: PanelProps) {
  const { locale } = useI18n();
  const l = labels[locale],
    r = rolloutLabels[locale];
  return (
    <div role="alert" className={alertWarning + ' space-y-2'} data-testid="fleet-reconciliation">
      <h3 className="flex items-center gap-2 font-semibold">
        <ShieldAlert size={17} aria-hidden />
        {r.reconcile}
      </h3>
      <p>{r.reconcileHint}</p>
      <button
        type="button"
        className={btnSecondary}
        data-testid="fleet-reconcile"
        disabled={!!state.locked || !!site.busy || !site.reconciliation_revision}
        onClick={() => {
          if (!window.confirm([site.name, site.id, r.confirmReconcile].join('\n'))) return;
          void state.save(
            'reconcile',
            () =>
              request<Site>(sitePath(site.id) + '/reconcile', l.failed, {
                revision: site.reconciliation_revision,
                confirm: true,
              }),
            l.saved
          );
        }}
      >
        {r.reconciled}
      </button>
    </div>
  );
}

function RecoverySummary({ site, details = false }: { site: Site; details?: boolean }) {
  const { locale } = useI18n();
  const r = rolloutLabels[locale],
    result = site.recovery;
  const seconds = new Intl.NumberFormat(locale, {
    style: 'unit',
    unit: 'second',
    maximumFractionDigits: 3,
  });
  return (
    <div data-testid="fleet-recovery" className="text-sm">
      <p className="text-xs font-medium text-muted">{r.lastRecovery}</p>
      <p className="mt-1 font-semibold">{displayTime(result?.checked_at ?? null, locale)}</p>
      {result && (
        <>
          <p className="text-xs text-muted">{r[result.mode]}</p>
          <dl className="mt-3 space-y-1 text-xs tabular-nums">
            <div className="flex flex-wrap justify-between gap-1">
              <dt>{r.duration} (RTO)</dt>
              <dd>{seconds.format(result.duration_ms / 1000)}</dd>
            </div>
            <div className="flex flex-wrap justify-between gap-1">
              <dt>{r.rpo} (RPO)</dt>
              <dd>{seconds.format(result.rpo_seconds)}</dd>
            </div>
          </dl>
          {details && (
            <ul className="mt-4 grid gap-2 sm:grid-cols-2">
              {result.checks.map((key) => (
                <li key={key} className="flex items-center gap-2 text-xs">
                  <CircleCheck aria-hidden size={15} className="shrink-0 text-success" />
                  {Object.hasOwn(r, key) ? r[key as keyof typeof r] : key}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

export function RecoveryCheck({ site, state }: PanelProps) {
  const { locale } = useI18n();
  return (
    <section className="space-y-4 rounded-xl border border-border p-4">
      <RecoverySummary site={site} details />
      <button
        type="button"
        className={btnSecondary}
        disabled={!!state.locked || !canRun(site, 'restore_check')}
        data-testid="fleet-action-restore_check"
        onClick={() => state.run(site, 'restore_check')}
      >
        {state.locked === 'restore_check' ? (
          <LoaderCircle size={16} className="animate-spin" aria-hidden />
        ) : (
          <DatabaseBackup size={16} aria-hidden />
        )}
        {rolloutLabels[locale].restore_check}
      </button>
    </section>
  );
}

export function Availability({ site, state }: PanelProps) {
  const { locale } = useI18n();
  const l = labels[locale],
    r = rolloutLabels[locale];
  const probe = site.probe_status;
  const connection =
    site.database === 'postgresql' ? 'PostgreSQL' : site.database === 'sqlite' ? 'SQLite' : '—';
  return (
    <section className="space-y-4">
      <div className="grid min-w-0 gap-3 sm:grid-cols-2">
        <div
          data-testid="fleet-probe"
          className="min-w-0 rounded-xl border border-border p-4 text-sm"
        >
          <p className="text-xs font-medium text-muted">{r.probe}</p>
          <p
            className={
              'mt-1 font-semibold ' +
              (probe === 'failed'
                ? 'text-danger'
                : probe === 'stale'
                  ? 'text-warning'
                  : probe === 'ready'
                    ? 'text-success'
                    : '')
            }
          >
            {probe === 'ready'
              ? r.passed
              : probe === 'stale' || probe === 'failed'
                ? r[probe]
                : l.unknown}
          </p>
          {site.probed_at && (
            <p className="text-xs text-muted">{displayTime(site.probed_at, locale)}</p>
          )}
          {site.domain && !site.operations?.includes('probe') && !site.busy && (
            <p className="mt-2 text-xs text-warning">{r.probe_missing}</p>
          )}
          {site.domain && (
            <button
              type="button"
              className={btnSecondary + ' mt-3'}
              data-testid="fleet-action-probe"
              disabled={!!state.locked || !canRun(site, 'probe')}
              onClick={() => state.run(site, 'probe')}
            >
              <Globe2 size={16} aria-hidden />
              {l.check}
            </button>
          )}
        </div>
        <div className="min-w-0 rounded-xl border border-border p-4">
          <RecoverySummary site={site} />
        </div>
      </div>
      <div data-testid="fleet-operations">
        <h3 className={cardTitleClass}>{r.available}</h3>
        <p className="mt-1 text-sm text-muted">
          {r.database} · <bdi>{connection}</bdi>
        </p>
        <ul className="mt-2 flex flex-wrap gap-1.5">
          {site.operations
            ?.filter((op) => canRun(site, op))
            .map((op) => (
              <li key={op} className="rounded-md bg-surface-muted px-2 py-1 text-xs">
                {operationName(locale, op)}
              </li>
            ))}
        </ul>
      </div>
    </section>
  );
}
