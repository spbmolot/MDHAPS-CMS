'use client';

import { useEffect, useState } from 'react';
import {
  Archive as ArchiveIcon,
  ArrowUpCircle,
  Check,
  CirclePlus,
  DatabaseBackup,
  Globe2,
  LoaderCircle,
  LockKeyhole,
  ShieldCheck,
  UserRoundPlus,
  X,
} from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import {
  alertError,
  alertWarning,
  btnPrimary,
  btnSecondary,
  btnSmSecondary,
  cardTitleClass,
  checkboxClass,
  helpTextClass,
  inputClass,
  inputSmClass,
  labelClass,
} from '@/components/ui';
import { labels } from './labels';
import { canRun, displayTime, sitePath, type Archive, type Client, type Site } from './types';
import { RecoveryCheck } from './Recovery';
import { request, type FleetState } from './useFleet';

export type PanelProps = { state: FleetState; site: Site };

export function Domains({ state, site }: PanelProps) {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const [hostname, setHostname] = useState(site.domain || '');
  const disabled = !!state.locked || !canRun(site, 'domain');
  const changed = hostname.trim() !== (site.domain || '');
  return (
    <div className="space-y-6">
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          if (!changed || disabled) return;
          const saved = await state.run(site, 'domain', { domain: hostname.trim() || null });
          if (saved) setHostname(saved.domain || '');
        }}
      >
        <label htmlFor="site-domain" className={cardTitleClass + ' mb-3 flex items-center gap-2'}>
          <Globe2 size={18} aria-hidden />
          {l.domain}
        </label>
        <div className="flex flex-wrap gap-2">
          <input
            className={inputClass + ' min-w-0 flex-[1_1_14rem]'}
            dir="ltr"
            id="site-domain"
            value={hostname}
            data-testid="fleet-domain"
            placeholder="studio.example.com"
            maxLength={253}
            autoCapitalize="none"
            onChange={(e) => setHostname(e.target.value)}
            disabled={disabled}
          />
          <button
            data-testid="fleet-action-domain"
            className={btnPrimary}
            type="submit"
            disabled={disabled || !changed}
          >
            {t('common.save')}
          </button>
        </div>
        <p className={helpTextClass}>
          {l.domainHint} {l.proxy}
        </p>
      </form>
      <div className="space-y-3 border-t border-border pt-5">
        <h3 className={cardTitleClass + ' flex items-center gap-2'}>
          <LockKeyhole size={18} aria-hidden />
          {l.certificate}
        </h3>
        <p className="text-sm font-semibold">
          {l[site.certificate_status]}
          {site.certificate_expires_at && (
            <span className="ms-2 font-normal text-muted">
              {l.expires} {displayTime(site.certificate_expires_at, locale)}
            </span>
          )}
        </p>
        <p className={helpTextClass}>{l.certHint}</p>
        <button
          data-testid="fleet-action-certificate"
          className={btnSecondary}
          disabled={!!state.locked || !canRun(site, 'certificate') || !site.domain || changed}
          onClick={() => state.run(site, 'certificate')}
        >
          <ShieldCheck size={16} aria-hidden />
          {l.certCheck}
        </button>
      </div>
    </div>
  );
}

export function Backups({ state, site }: PanelProps) {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const [list, setList] = useState<Archive[] | null>();
  const [attempt, reload] = useState(0);
  useEffect(() => {
    if (!site.provisioned || site.busy || state.locked) return;
    const controller = new AbortController();
    void request<Archive[]>(
      sitePath(site.id) + '/backups',
      l.loadError,
      undefined,
      undefined,
      controller.signal
    )
      .then((result) => {
        if (!controller.signal.aborted) setList(result);
      })
      .catch(() => {
        if (!controller.signal.aborted) setList(null);
      });
    return () => controller.abort();
  }, [
    site.id,
    site.provisioned,
    site.busy,
    site.backups,
    site.last_backup_at,
    state.locked,
    attempt,
    l,
  ]);
  const size = new Intl.NumberFormat(locale, {
    style: 'unit',
    unit: 'megabyte',
    maximumFractionDigits: 2,
  });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className={cardTitleClass}>
          {l.archives} · {site.backups}
        </h3>
        <button
          type="button"
          data-testid="fleet-action-backup"
          className={btnPrimary}
          disabled={!!state.locked || !canRun(site, 'backup')}
          onClick={() => state.run(site, 'backup')}
        >
          {state.locked === 'backup' ? (
            <LoaderCircle className="animate-spin" size={17} aria-hidden />
          ) : (
            <DatabaseBackup size={17} aria-hidden />
          )}
          {l.backup}
        </button>
      </div>
      <p className={helpTextClass}>{l.backupHint}</p>
      <RecoveryCheck state={state} site={site} />
      {list === null ? (
        <div className={alertError}>
          {t('operations.loadError')}{' '}
          <button type="button" className="underline" onClick={() => reload((v) => v + 1)}>
            {l.retry}
          </button>
        </div>
      ) : !list ? (
        <p className="text-sm text-muted">{t('common.loading')}</p>
      ) : list.length === 0 ? (
        <p className="rounded-xl bg-surface-muted p-5 text-center text-sm text-muted">
          {t('operations.noBackup')}
        </p>
      ) : (
        <ul className="max-h-[26rem] divide-y divide-border overflow-auto border-y border-border">
          {list.map((item) => (
            <li key={item.name} className="flex items-center gap-3 py-3 text-sm">
              <ArchiveIcon size={18} className="shrink-0 text-muted" aria-hidden />
              <div className="min-w-0 flex-1">
                <p dir="auto" className="break-all font-medium">
                  {item.name}
                </p>
                <time className="text-xs text-muted" dateTime={item.created_at}>
                  {displayTime(item.created_at, locale)}
                </time>
              </div>
              <span className="text-xs tabular-nums text-muted" title={l.size}>
                {size.format(item.size / 1_000_000)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function Updates({ state, site }: PanelProps) {
  const { locale } = useI18n();
  const l = labels[locale];
  const components = [
    ['update_cms', site.cms_version],
    ['update_theme', site.theme_version],
    ['update_plugins', site.plugins_version],
  ] as const;
  return (
    <div className="space-y-4">
      <p className={helpTextClass}>{l.release}</p>
      <div className="divide-y divide-border border-y border-border">
        {components.map(([key, version]) => (
          <div key={key} className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div className="min-w-0">
              <h3 className="font-medium">
                {l[key]}
                {key === 'update_theme' && ' · ' + site.template}
              </h3>
              <bdi className="break-all text-sm text-muted">{version || '—'}</bdi>
            </div>
            <button
              className={btnSecondary}
              type="button"
              data-testid={'fleet-action-' + key}
              disabled={!!state.locked || !canRun(site, key)}
              onClick={() => {
                if (
                  window.confirm(
                    site.name +
                      ' · ' +
                      l[key] +
                      '\n\n' +
                      l.confirm +
                      '\n' +
                      l.release +
                      '\n' +
                      l.restart
                  )
                )
                  void state.run(site, key);
              }}
            >
              {state.locked === key ? (
                <LoaderCircle size={16} className="animate-spin" aria-hidden />
              ) : (
                <ArrowUpCircle size={16} aria-hidden />
              )}
              {l.update}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

export function Access({ site, state }: PanelProps) {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const clients = state.data?.clients || [];
  const [draft, setDraft] = useState<string[] | null>(null);
  const [registering, setRegistering] = useState(false);
  const assigned = (site.client_ids || []).filter((id) => clients.some((c) => c.id === id));
  const selected = draft || assigned;
  const disabled = !!state.locked || !!site.busy;
  function toggle(id: string, checked: boolean) {
    setDraft(checked ? [...selected, id] : selected.filter((value) => value !== id));
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className={cardTitleClass}>{l.clients}</h3>
        <button
          type="button"
          className={btnSmSecondary}
          disabled={disabled}
          data-testid="fleet-new-client"
          onClick={() => setRegistering((v) => !v)}
          aria-expanded={registering}
        >
          {registering ? <X size={15} aria-hidden /> : <UserRoundPlus size={15} aria-hidden />}
          {registering ? t('common.cancel') : l.newClient}
        </button>
      </div>
      <p className={helpTextClass}>{l.accessHint}</p>
      {registering && (
        <form
          method="post"
          className="space-y-3 rounded-xl border border-border bg-surface-muted/50 p-4"
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const data = Object.fromEntries(new FormData(form));
            const added = await state.save(
              'client',
              () => request<Client>('/api/fleet/clients', l.failed, data),
              l.assign
            );
            if (added) {
              form.reset();
              setRegistering(false);
              toggle(added.id, true);
            }
          }}
        >
          <label className="block">
            <span className={labelClass}>{t('users.username')}</span>
            <input
              data-testid="fleet-client-name"
              name="username"
              required
              maxLength={50}
              className={inputSmClass}
              autoComplete="off"
            />
          </label>
          <label className="block">
            <span className={labelClass}>{t('users.email')}</span>
            <input
              name="email"
              data-testid="fleet-client-email"
              type="email"
              dir="ltr"
              required
              className={inputSmClass}
              autoComplete="off"
            />
          </label>
          <label className="block">
            <span className={labelClass}>{t('users.password')}</span>
            <input
              name="password"
              data-testid="fleet-client-password"
              type="password"
              required
              minLength={8}
              maxLength={72}
              className={inputSmClass}
              autoComplete="new-password"
            />
          </label>
          <button
            disabled={disabled}
            data-testid="fleet-client-create"
            type="submit"
            className={btnSecondary}
          >
            <CirclePlus size={16} aria-hidden />
            {t('common.create')}
          </button>
        </form>
      )}
      {!!clients.length && (
        <>
          <div className="max-h-72 divide-y divide-border overflow-auto border-y border-border">
            {clients.map((client) => (
              <label
                key={client.id}
                className="flex cursor-pointer items-center gap-3 px-2 py-3 text-sm hover:bg-surface-muted"
              >
                <input
                  type="checkbox"
                  className={checkboxClass + ' shrink-0'}
                  data-testid={'fleet-client-' + client.id}
                  disabled={disabled}
                  checked={selected.includes(client.id)}
                  onChange={(e) => toggle(client.id, e.target.checked)}
                />
                <span className="min-w-0 break-all">
                  <bdi className="block font-semibold">{client.username}</bdi>
                  <bdi className="text-xs text-muted">{client.email}</bdi>
                </span>
              </label>
            ))}
          </div>
          {draft && <p className={alertWarning}>{l.assign}</p>}
          <button
            className={btnPrimary}
            type="button"
            data-testid="fleet-save-access"
            disabled={disabled || !draft}
            onClick={async () => {
              const result = await state.save(
                'access',
                () =>
                  request<Site>(
                    sitePath(site.id) + '/access',
                    l.failed,
                    { client_ids: selected },
                    'PUT'
                  ),
                l.saved
              );
              if (result) setDraft(null);
            }}
          >
            <Check size={16} aria-hidden />
            {l.grant}
          </button>
        </>
      )}
    </div>
  );
}
