'use client';

import { useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  ChevronDown,
  CircleAlert,
  Layers,
  LoaderCircle,
  Plus,
  X,
} from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import {
  alertError,
  alertWarning,
  btnPrimary,
  btnSecondary,
  btnSmSecondary,
  cardClass,
  cardTitleClass,
  checkboxClass,
  inputSmClass,
} from '@/components/ui';
import { labels } from './labels';
import { rolloutLabels } from './rolloutLabels';
import { failureMessage } from './rolloutMessages';
import { canRun, displayTime, type Site, type Rollout } from './types';
import { request, type FleetState } from './useFleet';

const endpoint = '/api/fleet/rollouts';
const wave = (index: number) => (index < 1 ? 1 : index < 4 ? 2 : 3);

function eligible(site?: Site) {
  return !!site && canRun(site, 'update_cms') && (!site.domain || canRun(site, 'probe'));
}

type Props = { state: FleetState; sites: Site[]; onSite: (id: string) => void };

function Plan({
  sites,
  disabled,
  start,
}: {
  sites: Site[];
  disabled: boolean;
  start: (ids: string[]) => void;
}) {
  const { locale, t } = useI18n();
  const l = labels[locale],
    r = rolloutLabels[locale];
  const [ids, setIds] = useState<string[]>([]);
  const [query, setQuery] = useState('');
  const term = query.toLocaleLowerCase(locale).trim();
  const byId = new Map(sites.map((site) => [site.id, site]));
  const available = sites.filter((site) =>
    [site.name, site.id, site.domain].some((value) =>
      value?.toLocaleLowerCase(locale).includes(term)
    )
  );
  const ready = ids.length > 0 && ids.every((id) => eligible(byId.get(id)));
  function remove(id: string) {
    setIds(ids.filter((item) => item !== id));
  }
  function move(index: number, step: number) {
    const order = [...ids];
    order.splice(index + step, 0, ...order.splice(index, 1));
    setIds(order);
  }
  return (
    <div className="space-y-4" data-testid="fleet-rollout-plan">
      <p className="text-sm text-muted">
        {r.intro} {l.release}
      </p>
      <div className="grid min-w-0 items-start gap-4 md:grid-cols-2">
        <div className="min-w-0">
          <input
            className={inputSmClass}
            type="search"
            placeholder={l.search}
            aria-label={l.search}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <div className="mt-2 max-h-72 divide-y divide-border overflow-auto">
            {!available.length && <p className="p-3 text-sm text-muted">{l.noResults}</p>}
            {available.map((site) => {
              const selected = ids.includes(site.id);
              const allowed = eligible(site);
              return (
                <label
                  key={site.id}
                  className="flex items-center gap-3 p-2 text-sm hover:bg-surface-muted"
                >
                  <input
                    type="checkbox"
                    checked={selected}
                    className={checkboxClass + ' shrink-0'}
                    data-testid={'fleet-select-' + site.id}
                    disabled={disabled || (!selected && (!allowed || ids.length >= 10))}
                    onChange={() => (selected ? remove(site.id) : setIds([...ids, site.id]))}
                  />
                  <span className="min-w-0 flex-1">
                    <bdi className="block truncate font-semibold">{site.name}</bdi>
                    <bdi dir="ltr" className="block truncate text-xs text-muted">
                      {site.id}
                      {site.domain && ' · ' + site.domain}
                    </bdi>
                    {!allowed && (
                      <span className="block text-xs text-warning">
                        {site.busy
                          ? l.busy
                          : site.reconciliation_required
                            ? r.reconcile
                            : site.restart_required
                              ? r.restart
                              : site.domain && !canRun(site, 'probe')
                                ? r.probe_missing
                                : l.check}
                      </span>
                    )}
                  </span>
                  <bdi className="max-w-[35%] truncate text-xs text-muted">{site.cms_version}</bdi>
                </label>
              );
            })}
          </div>
        </div>
        <div className="min-w-0 space-y-3 rounded-xl border border-border p-3">
          <h3 className="flex flex-wrap items-center justify-between gap-2 text-sm font-semibold">
            {r.order}
            <bdi className="tabular-nums">{ids.length} / 10</bdi>
          </h3>
          {!ids.length && <p className="text-sm text-muted">{l.select}</p>}
          <ol data-testid="fleet-order">
            {ids.map((id, index) => (
              <li key={id}>
                {[0, 1, 4].includes(index) && (
                  <h4 className="mb-1 mt-3 border-b border-border pb-1 text-xs font-semibold text-primary">
                    {r.wave} {wave(index)}
                  </h4>
                )}
                <div className="flex items-center gap-2 py-1 text-sm">
                  <span className="w-4 text-xs tabular-nums text-muted">{index + 1}</span>
                  <bdi
                    className={
                      'min-w-0 flex-1 break-all ' + (!eligible(byId.get(id)) ? 'text-danger' : '')
                    }
                  >
                    {id}
                  </bdi>
                  {(['moveUp', 'moveDown', 'remove'] as const).map((action, i) => {
                    const Icon = [ArrowUp, ArrowDown, X][i];
                    return (
                      <button
                        key={action}
                        type="button"
                        className="rounded-md p-2 hover:bg-surface-muted disabled:opacity-30"
                        aria-label={t(`builder.${action}`, { label: id })}
                        data-testid={'fleet-' + action + '-' + id}
                        disabled={
                          disabled ||
                          (i === 0 && index === 0) ||
                          (i === 1 && index === ids.length - 1)
                        }
                        onClick={() => (i === 2 ? remove(id) : move(index, i === 0 ? -1 : 1))}
                      >
                        <Icon size={15} aria-hidden />
                      </button>
                    );
                  })}
                </div>
              </li>
            ))}
          </ol>
          <button
            type="button"
            className={btnPrimary}
            data-testid="fleet-rollout-start"
            disabled={disabled || !ready}
            onClick={() => {
              if (window.confirm([r.start, ids[0], l.release].join('\n'))) start(ids);
            }}
          >
            {r.start}
          </button>
        </div>
      </div>
    </div>
  );
}

function Log({
  plan,
  disabled,
  onSite,
  decide,
}: {
  plan: Rollout;
  disabled: boolean;
  onSite: Props['onSite'];
  decide: (action: 'advance' | 'cancel') => void;
}) {
  const { locale } = useI18n();
  const r = rolloutLabels[locale];
  const blocked = plan.status === 'reconcile' || plan.status === 'failed';
  const restart = plan.status === 'restart';
  const confirm = restart ? r.resume : r.advance;
  return (
    <div
      className="space-y-3"
      data-testid="fleet-rollout-log"
      data-status={plan.status}
      data-revision={plan.revision}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <p role="status" className="flex items-center gap-2 font-semibold">
          {plan.status === 'running' && (
            <LoaderCircle size={16} aria-hidden className="animate-spin" />
          )}
          {r.wave} {plan.wave} · {r[plan.status]}
        </p>
        <time className="text-xs text-muted" dateTime={plan.updated_at}>
          {displayTime(plan.updated_at, locale)}
        </time>
      </div>
      {blocked && (
        <p className={alertWarning} role="alert">
          {plan.status === 'reconcile' ? r.reconcileHint : r.stopHint}
        </p>
      )}
      {restart && <p className={alertWarning}>{r.restartHint}</p>}
      <ol className="grid min-w-0 gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {plan.sites.map((site, index) => (
          <li
            key={site.id}
            data-testid={'fleet-result-' + site.id}
            data-state={site.state}
            className={
              'min-w-0 rounded-xl border px-3 py-2 text-sm ' +
              (site.state === 'failed' || site.state === 'reconcile'
                ? 'border-danger/60'
                : site.state === 'running' || site.state === 'restart'
                  ? 'border-primary/60 bg-primary/5'
                  : 'border-border')
            }
          >
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
              <span>
                {r.wave} {wave(index)}
              </span>
              <span className={site.state === 'updated' ? 'text-success' : ''}>
                {r[site.state]}
              </span>
            </div>
            <button
              type="button"
              disabled={disabled}
              className="my-1 block max-w-full break-all text-start font-semibold text-primary underline-offset-2 hover:underline"
              onClick={() => onSite(site.id)}
            >
              <bdi>
                {index + 1}. {site.id}
              </bdi>
            </button>
            {(site.before || site.after) && (
              <bdi dir="ltr" className="block break-all text-xs text-muted">
                {site.before || '—'}
                {site.after && ' → ' + site.after}
              </bdi>
            )}
            {site.error && !(site.state === 'reconcile' && plan.status === 'reconcile') && (
              <p className="mt-1 text-xs text-danger">{failureMessage(locale, site.error)}</p>
            )}
          </li>
        ))}
      </ol>
      {(plan.status === 'waiting' || restart) && (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={btnPrimary}
            data-testid="fleet-advance"
            disabled={disabled}
            onClick={() => {
              const targetWave = restart ? plan.wave : plan.wave + 1;
              const targets = plan.sites.filter(
                (site, index) => site.state !== 'updated' && wave(index) === targetWave
              );
              if (window.confirm([confirm, ...targets.map((s) => s.id)].join('\n')))
                decide('advance');
            }}
          >
            {confirm}
          </button>
          <button
            type="button"
            className={btnSecondary}
            data-testid="fleet-cancel"
            disabled={disabled}
            onClick={() => {
              if (window.confirm(r.confirmCancel)) decide('cancel');
            }}
          >
            {r.cancel}
          </button>
        </div>
      )}
    </div>
  );
}

export function Rollouts({ sites, state, onSite }: Props) {
  const { locale } = useI18n();
  const l = labels[locale],
    r = rolloutLabels[locale];
  const [open, setOpen] = useState(false);
  const [plans, setPlans] = useState<Rollout[] | null>();
  const [choice, setChoice] = useState('');
  const [attempt, retry] = useState(0);
  const active = plans?.find((plan) => ['running', 'waiting', 'restart'].includes(plan.status));
  const running = active?.status === 'running';
  const { locked, refresh } = state;
  useEffect(() => {
    if (locked) return;
    const controller = new AbortController();
    const { signal } = controller;
    let timer: number | undefined;
    async function load() {
      try {
        const result = await request<Rollout[]>(
          endpoint,
          l.loadError,
          undefined,
          undefined,
          signal
        );
        if (signal.aborted) return;
        setPlans(result);
        if (running && !result.some((p) => p.status === 'running')) void refresh();
        if (running && result.some((p) => p.status === 'running'))
          timer = window.setTimeout(load, 3000);
      } catch {
        if (!signal.aborted) setPlans(null);
      }
    }
    void load();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [attempt, sites, locked, running, l, refresh]);
  const selected =
    plans?.find((plan) => plan.id === choice) ||
    (choice === 'new' && !active ? undefined : active || plans?.[0]);
  async function post(path: string, body: object) {
    const result = await state.save(
      'rollout',
      () => request<Rollout>(path, l.failed, body),
      r.accepted
    );
    if (result) {
      setChoice(result.id);
      setPlans((old) => [result, ...(old || []).filter((p) => p.id !== result.id)]);
    }
  }
  const latest = active || plans?.[0];
  return (
    <section className={cardClass + ' min-w-0'}>
      <button
        type="button"
        className="flex w-full flex-wrap items-center gap-3 p-4 text-start sm:px-5"
        data-testid="fleet-rollouts"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <Layers size={19} aria-hidden className="shrink-0 text-primary" />
        <span className={cardTitleClass + ' min-w-0 flex-1'}>{r.group}</span>
        {plans === null && <CircleAlert size={16} aria-label={l.error} className="text-danger" />}
        {latest && (
          <span
            className={
              'text-xs font-medium ' +
              (['failed', 'reconcile'].includes(latest.status) ? 'text-danger' : 'text-muted')
            }
          >
            {r[latest.status]}
          </span>
        )}
        <bdi
          dir="ltr"
          className="rounded-lg bg-primary/10 px-2 py-1 text-xs font-semibold text-primary"
        >
          1 → 3 → 6
        </bdi>
        <ChevronDown size={16} aria-hidden className={open ? 'rotate-180' : ''} />
      </button>
      <div hidden={!open} className="space-y-4 border-t border-border p-4 sm:p-5">
        {plans === null ? (
          <div className={alertError}>
            {l.loadError}{' '}
            <button type="button" className="underline" onClick={() => retry((v) => v + 1)}>
              {l.retry}
            </button>
          </div>
        ) : !plans ? (
          <LoaderCircle size={17} aria-label={l.busy} className="animate-spin" />
        ) : (
          <>
            {!!plans.length && (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="flex min-w-0 flex-wrap items-center gap-2 text-sm font-medium">
                  {l.history}
                  <select
                    className={inputSmClass + ' min-w-0 sm:w-auto'}
                    value={selected?.id || 'new'}
                    onChange={(e) => setChoice(e.target.value)}
                    disabled={!!locked}
                    data-testid="fleet-history"
                  >
                    {!active && <option value="new">{r.newGroup}</option>}
                    {plans.map((plan) => (
                      <option key={plan.id} value={plan.id}>
                        {displayTime(plan.created_at, locale)} · {r[plan.status]} ·{' '}
                        {plan.sites[0]?.id}
                      </option>
                    ))}
                  </select>
                </label>
                {!active && !!selected && (
                  <button
                    type="button"
                    className={btnSmSecondary}
                    disabled={!!locked}
                    onClick={() => setChoice('new')}
                    data-testid="fleet-new-group"
                  >
                    <Plus size={15} aria-hidden />
                    {r.newGroup}
                  </button>
                )}
              </div>
            )}
            {selected ? (
              <Log
                plan={selected}
                onSite={onSite}
                disabled={!!locked}
                decide={(action) =>
                  post(endpoint + '/' + encodeURIComponent(selected.id) + '/' + action, {
                    revision: selected.revision,
                    confirm: true,
                  })
                }
              />
            ) : (
              <Plan
                sites={sites}
                disabled={!!locked}
                start={(ids) => post(endpoint, { site_ids: ids, confirm: true })}
              />
            )}
          </>
        )}
      </div>
    </section>
  );
}
