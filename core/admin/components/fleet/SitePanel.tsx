'use client';

import { useState, type ReactNode } from 'react';
import {
  Activity,
  ArrowUpRight,
  Boxes,
  CalendarClock,
  ChevronRight,
  CircleCheck,
  CircleX,
  DatabaseBackup,
  ExternalLink,
  Globe2,
  History,
  LayoutGrid,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  UsersRound,
  type LucideIcon,
} from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import {
  alertWarning,
  badgeBase,
  btnPrimary,
  btnSecondary,
  cardClass,
  cardTitleClass,
} from '@/components/ui';
import { labels } from './labels';
import { operationName, failureMessage } from './rolloutMessages';
import { Availability, Reconcile } from './Recovery';
import { canRun, displayTime, publicLink, type Site } from './types';
import { TemplateArt } from './Forms';
import { Access, Backups, Domains, Updates, type PanelProps } from './Operations';

const tabs = [
  ['overview', LayoutGrid],
  ['domains', Globe2],
  ['backups', DatabaseBackup],
  ['updates', Boxes],
  ['access', UsersRound],
] as const;
type Tab = (typeof tabs)[number][0];

const healthTone = {
  ready: 'text-success bg-success/10',
  degraded: 'text-warning bg-warning/10',
  unknown: 'text-muted bg-surface-muted',
  offline: 'text-danger bg-danger/10',
};

export function Health({ site }: { site: Site }) {
  const { locale } = useI18n();
  const l = labels[locale];
  return (
    <span className={badgeBase + ' ' + (site.busy ? healthTone.unknown : healthTone[site.status])}>
      {site.busy ? (
        <LoaderCircle size={12} aria-hidden className="animate-spin" />
      ) : (
        <span className="size-1.5 rounded-full bg-current" aria-hidden />
      )}
      {site.busy ? l.busy : l[site.status]}
    </span>
  );
}

function Metric({
  icon: Icon,
  label,
  value,
  detail,
  action,
}: {
  icon: LucideIcon;
  label: string;
  value: ReactNode;
  detail?: ReactNode;
  action?: () => void;
}) {
  const body = (
    <>
      <span className="flex items-center gap-2 text-xs font-medium text-muted">
        <Icon size={16} className="shrink-0" aria-hidden />
        {label}
        {action && (
          <ChevronRight size={15} aria-hidden className="ms-auto shrink-0 rtl:rotate-180" />
        )}
      </span>
      <span className="mt-2 block break-words text-sm font-semibold">{value}</span>
      {detail && <span className="mt-1 block text-xs text-muted">{detail}</span>}
    </>
  );
  const style = 'min-w-0 rounded-xl border border-border p-4 text-start';
  return action ? (
    <button
      type="button"
      onClick={action}
      className={style + ' transition-colors hover:border-primary/60 hover:bg-primary/5'}
    >
      {body}
    </button>
  ) : (
    <div className={style}>{body}</div>
  );
}

function Startup({ site }: { site: Site }) {
  const { locale } = useI18n();
  const l = labels[locale];
  const [shell, setShell] = useState<'PowerShell' | 'Bash'>('PowerShell');
  const env = shell === 'PowerShell' ? '$env:' : '$';
  const command = 'python deploy/installers/fleet_site.py';
  const path = `"${env}FLEET_DIR/sites/${site.id}"`;
  return (
    <details
      className="group rounded-xl border border-border p-4 text-sm"
      data-testid="fleet-startup"
    >
      <summary className="cursor-pointer font-semibold text-primary">{l.localRun}</summary>
      <p className="my-3 text-muted">{l.runHint}</p>
      <div className="mb-2 flex gap-3" dir="ltr">
        {(['PowerShell', 'Bash'] as const).map((name) => (
          <button
            key={name}
            type="button"
            className={
              shell === name
                ? 'font-semibold text-primary underline underline-offset-4'
                : 'text-muted'
            }
            aria-pressed={shell === name}
            onClick={() => setShell(name)}
          >
            {name}
          </button>
        ))}
      </div>
      <pre
        className="whitespace-pre-wrap rounded-lg bg-surface-muted p-3 text-xs leading-5 [overflow-wrap:anywhere]"
        dir="ltr"
      >
        <code>{`${command} prepare --site ${path}\n${command} run --site ${path} --redis-url "${env}SITE_REDIS_URL"`}</code>
      </pre>
    </details>
  );
}

function Overview({ state, site, onTab }: PanelProps & { onTab: (tab: Tab) => void }) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const manage = state.data?.manage;
  const time = (value: string | null) => displayTime(value, locale);
  const go = (tab: Tab) => (manage && site.provisioned ? () => onTab(tab) : undefined);
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
          <Activity size={16} aria-hidden />
          {l.checked}
          <span className="font-medium text-foreground">{time(site.checked_at)}</span>
        </p>
        {manage && (
          <button
            data-testid={site.provisioned ? 'fleet-action-check' : 'fleet-action-provision'}
            className={btnSecondary}
            type="button"
            disabled={!!state.locked || !!site.busy || (site.provisioned && !canRun(site, 'check'))}
            onClick={() => state.run(site, site.provisioned ? 'check' : 'provision')}
          >
            <RefreshCw size={15} className={state.locked ? 'animate-spin' : ''} aria-hidden />
            {site.provisioned ? l.check : l.provision}
          </button>
        )}
      </div>
      {manage && site.provisioned && (site.status === 'offline' || site.restart_required) && (
        <Startup site={site} />
      )}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Metric
          label={l.domain}
          icon={Globe2}
          value={<bdi>{site.domain || l.noDomain}</bdi>}
          action={go('domains')}
        />
        <Metric
          label={l.certificate}
          icon={ShieldCheck}
          value={l[site.certificate_status]}
          detail={
            site.certificate_expires_at && l.expires + ' ' + time(site.certificate_expires_at)
          }
          action={go('domains')}
        />
        <Metric
          label={t('operations.backup')}
          icon={DatabaseBackup}
          value={site.last_backup_at ? time(site.last_backup_at) : t('operations.noBackup')}
          detail={site.backups ? l.archives + ' · ' + site.backups : undefined}
          action={go('backups')}
        />
        <Metric
          label={l.template}
          icon={Boxes}
          value={site.template === 'studio' ? l.studio : l.journal}
          detail={site.cms_version ? 'MDHAPS ' + site.cms_version : undefined}
          action={go('updates')}
        />
      </div>
      {manage && site.provisioned && <Availability state={state} site={site} />}
      {manage && !!site.history?.length && (
        <section>
          <h3 className={cardTitleClass + ' flex items-center gap-2'}>
            <History size={17} aria-hidden />
            {l.history}
          </h3>
          <ul className="mt-2 max-h-56 divide-y divide-border overflow-auto">
            {site.history.map((entry, i) => {
              const text = operationName(locale, entry.action);
              const Icon = entry.ok ? CircleCheck : CircleX;
              return (
                <li
                  key={entry.at + i}
                  className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm"
                >
                  <span className="flex min-w-0 items-center gap-2 break-words">
                    <Icon
                      aria-label={entry.ok ? l.complete : l.error}
                      className={entry.ok ? 'shrink-0 text-success' : 'shrink-0 text-danger'}
                      size={15}
                    />
                    <span>
                      {text}
                      {!entry.ok && entry.message && (
                        <span className="block text-xs text-danger">
                          {failureMessage(locale, entry.message)}
                        </span>
                      )}
                    </span>
                    {entry.action === 'check' &&
                      entry.message &&
                      Object.hasOwn(healthTone, entry.message) && (
                        <span className="text-xs text-muted">
                          {l[entry.message as Site['status']]}
                        </span>
                      )}
                  </span>
                  <time className="text-xs tabular-nums text-muted" dateTime={entry.at}>
                    {time(entry.at)}
                  </time>
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {!manage && <p className="flex gap-2 text-xs text-muted">{l.separate}</p>}
    </div>
  );
}

export default function SitePanel({ site, state }: PanelProps) {
  const { locale } = useI18n();
  const l = labels[locale];
  const [tab, setTab] = useState<Tab>('overview');
  const manage = !!state.data?.manage;
  const url = publicLink(site.url);
  const admin = publicLink(site.admin_url);
  const selected = manage && site.provisioned ? tab : 'overview';
  const choose = (key: Tab) => {
    state.clear();
    setTab(key);
  };
  return (
    <section
      className={cardClass + ' min-w-0 overflow-hidden'}
      data-testid="fleet-details"
      id="fleet-details"
      tabIndex={-1}
      data-site={site.id}
    >
      <header className="flex flex-wrap items-center justify-between gap-4 px-5 pt-5 sm:px-6 sm:pt-6">
        <div className="flex min-w-0 items-center gap-3">
          <div className="hidden w-[6.25rem] shrink-0 overflow-hidden rounded-lg border border-border sm:block">
            <TemplateArt template={site.template} />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="break-words text-xl font-bold tracking-tight [overflow-wrap:anywhere]">
                <bdi>{site.name}</bdi>
              </h2>
              <Health site={site} />
            </div>
            <bdi className="text-sm text-muted">{site.id}</bdi>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {url && (
            <a
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className={btnSecondary}
              data-testid="fleet-open-site"
            >
              {l.visit}
              <ArrowUpRight size={16} aria-hidden />
            </a>
          )}
          {admin && (
            <a
              href={admin}
              target="_blank"
              rel="noopener noreferrer"
              className={btnPrimary}
              data-testid="fleet-open-admin"
              title={l.separate}
            >
              {l.openAdmin}
              <ExternalLink size={15} aria-hidden />
            </a>
          )}
        </div>
      </header>
      {manage && site.provisioned && (
        <nav
          className="mt-4 flex flex-wrap gap-x-4 border-b border-border px-5 sm:gap-x-5 sm:px-6"
          aria-label={site.name}
          data-testid="fleet-tabs"
        >
          {tabs.map(([key, Icon]) => (
            <button
              key={key}
              data-testid={'fleet-tab-' + key}
              aria-pressed={selected === key}
              onClick={() => choose(key)}
              type="button"
              className={
                '-mb-px inline-flex items-center gap-1.5 border-b-2 py-3 text-sm font-medium transition-colors ' +
                (selected === key
                  ? 'border-primary text-primary'
                  : 'border-transparent text-muted hover:text-foreground')
              }
            >
              <Icon size={15} aria-hidden />
              {l[key]}
            </button>
          ))}
        </nav>
      )}
      <div className="space-y-4 p-5 sm:p-6">
        {manage && site.reconciliation_required && <Reconcile site={site} state={state} />}
        {manage && site.restart_required && (
          <p role="status" className={alertWarning + ' flex items-start gap-2'}>
            <CalendarClock className="shrink-0" size={17} aria-hidden />
            {l.restart}
          </p>
        )}
        {selected === 'overview' && <Overview state={state} site={site} onTab={choose} />}
        {selected === 'domains' && <Domains state={state} site={site} key={site.domain || ''} />}
        {selected === 'updates' && <Updates state={state} site={site} />}
        {selected === 'backups' && <Backups state={state} site={site} />}
        {selected === 'access' && (
          <Access state={state} site={site} key={JSON.stringify(site.client_ids)} />
        )}
      </div>
    </section>
  );
}
