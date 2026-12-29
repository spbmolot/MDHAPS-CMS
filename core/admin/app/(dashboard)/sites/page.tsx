'use client';

import { useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  Boxes,
  CheckCircle2,
  CircleAlert,
  CircleCheck,
  DatabaseBackup,
  Globe2,
  LayoutGrid,
  LoaderCircle,
  Palette,
  Plus,
  RefreshCw,
  Search,
  X,
} from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { useAccess } from '@/lib/access';
import {
  alertError,
  alertSuccess,
  btnPrimary,
  btnSecondary,
  cardClass,
  inputSmClass,
  pageTitleClass,
} from '@/components/ui';
import { labels } from '@/components/fleet/labels';
import { canRun, needsAttention, type Site } from '@/components/fleet/types';
import { useFleet } from '@/components/fleet/useFleet';
import SitePanel, { Health } from '@/components/fleet/SitePanel';
import { Rollouts } from '@/components/fleet/Rollouts';
import { BrandDialog, NewSite } from '@/components/fleet/Forms';

const filters = [
  ['all', LayoutGrid, (_site: Site) => true, 'text-primary bg-primary/10'],
  ['running', CircleCheck, (site: Site) => site.status === 'ready', 'text-success bg-success/10'],
  ['attention', CircleAlert, needsAttention, 'text-warning bg-warning/10'],
  [
    'unprotected',
    DatabaseBackup,
    (site: Site) => !site.last_backup_at,
    'text-muted bg-surface-muted',
  ],
] as const;

export default function SitesPage() {
  const state = useFleet();
  const { data, notice, failed, locked } = state;
  const { locale, t } = useI18n();
  const { account } = useAccess();
  const l = labels[locale];
  const [modal, setModal] = useState<'create' | 'brand' | null>(null);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<(typeof filters)[number][0]>('all');
  const selected = useSearchParams().get('site');
  if (!data)
    return failed ? (
      <div role="alert" className={alertError}>
        {l.loadError}{' '}
        <button onClick={() => state.refresh()} className="font-semibold underline">
          {l.retry}
        </button>
      </div>
    ) : (
      <p role="status" className="p-8 text-center text-sm text-muted">
        {t('common.loading')}
      </p>
    );
  if (!data.enabled || !account.fleet)
    return (
      <p className={alertError} role="alert">
        {t('access.denied')}
      </p>
    );
  const { sites, brand } = data;
  const manage = account.fleet.manage && data.manage;
  const canCheck = sites.some((site) => canRun(site, 'check'));
  const q = search.toLocaleLowerCase(locale).trim();
  const test = filters.find(([key]) => key === filter)![2];
  const matching = sites.filter(
    (site) =>
      test(site) &&
      [site.id, site.domain, site.name].some((s) => s?.toLocaleLowerCase(locale).includes(q))
  );
  const unavailable = !!selected && !sites.some((site) => site.id === selected);
  const active =
    matching.find((site) => site.id === selected) || (!unavailable ? matching[0] : undefined);

  function choose(id: string | null) {
    const url = new URL(window.location.href);
    if (id) url.searchParams.set('site', id);
    else url.searchParams.delete('site');
    if (url.href !== window.location.href)
      window.history.pushState(null, '', url.pathname + url.search);
  }
  function reset() {
    setFilter('all');
    setSearch('');
    if (unavailable) choose(null);
  }
  function close() {
    setModal(null);
    state.clear();
  }
  return (
    <div className="min-w-0 space-y-5" data-testid="fleet-panel">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h1 className={pageTitleClass}>{manage ? l.title : l.your}</h1>
          <div className="mt-1 flex items-center gap-2 text-sm text-muted">
            <span
              aria-hidden
              className="size-2.5 shrink-0 rounded-full border border-foreground/10"
              style={{ backgroundColor: brand.color }}
            />
            <bdi className="truncate">{brand.name}</bdi>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {manage ? (
            <button
              type="button"
              disabled={!!locked}
              data-testid="fleet-brand"
              className={btnSecondary}
              onClick={() => {
                state.clear();
                setModal('brand');
              }}
            >
              <Palette size={16} aria-hidden />
              {l.brand}
            </button>
          ) : null}
          {manage && canCheck ? (
            <button
              type="button"
              disabled={!!locked}
              data-testid="fleet-check-all"
              className={btnSecondary}
              onClick={state.checkAll}
            >
              <RefreshCw size={16} aria-hidden className={locked === 'all' ? 'animate-spin' : ''} />
              {l.checkAll}
            </button>
          ) : (
            <button
              type="button"
              aria-label={t('dashboard.refresh')}
              title={t('dashboard.refresh')}
              className={btnSecondary}
              disabled={!!locked}
              onClick={() => state.refresh()}
            >
              <RefreshCw size={16} aria-hidden />
            </button>
          )}
          {manage && (
            <button
              type="button"
              disabled={!!locked}
              data-testid="fleet-create"
              className={btnPrimary}
              onClick={() => {
                state.clear();
                setModal('create');
              }}
            >
              <Plus size={17} aria-hidden />
              {l.newSite}
            </button>
          )}
        </div>
      </header>
      {sites.length > 0 && (
        <div
          className={cardClass + ' grid grid-cols-2 overflow-hidden md:grid-cols-4'}
          role="group"
          aria-label={l.status}
        >
          {filters.map(([key, Icon, predicate, tone]) => (
            <button
              key={key}
              type="button"
              data-testid={'fleet-filter-' + key}
              aria-pressed={filter === key}
              disabled={!!locked}
              onClick={() => {
                state.clear();
                setFilter(filter === key ? 'all' : key);
                choose(null);
              }}
              className={
                'flex min-w-0 items-center gap-2.5 border-b-2 px-3 py-4 text-start transition hover:bg-surface-muted focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring sm:gap-3 sm:px-5 ' +
                (filter === key ? 'border-primary bg-primary/5' : 'border-transparent')
              }
            >
              <span
                className={'grid size-9 shrink-0 place-items-center rounded-xl sm:size-10 ' + tone}
              >
                <Icon size={19} aria-hidden />
              </span>
              <span className="min-w-0">
                <span className="block text-2xl font-semibold leading-7 tracking-tight tabular-nums">
                  {sites.filter(predicate).length.toLocaleString(locale)}
                </span>
                <span className="mt-0.5 block break-words text-xs font-medium text-muted">
                  {l[key]}
                </span>
              </span>
            </button>
          ))}
        </div>
      )}
      {!modal && notice && (
        <div
          role={notice.error ? 'alert' : 'status'}
          className={(notice.error ? alertError : alertSuccess) + ' flex items-center gap-2'}
        >
          {notice.error ? (
            <CircleAlert size={18} className="shrink-0" aria-hidden />
          ) : (
            <CheckCircle2 size={18} className="shrink-0" aria-hidden />
          )}
          <span className="min-w-0 flex-1 break-words">{notice.text}</span>
          <button
            type="button"
            className="p-1"
            aria-label={t('common.close')}
            onClick={state.clear}
          >
            <X size={16} aria-hidden />
          </button>
        </div>
      )}
      {manage && sites.length > 0 && (
        <Rollouts
          state={state}
          sites={sites}
          onSite={(id) => {
            reset();
            choose(id);
            requestAnimationFrame(() => document.getElementById('fleet-details')?.focus());
          }}
        />
      )}
      {!sites.length ? (
        <div className={cardClass + ' flex flex-col items-center gap-3 px-5 py-16 text-center'}>
          <span className="grid size-14 place-items-center rounded-2xl bg-primary/10 text-primary">
            <Globe2 size={26} aria-hidden />
          </span>
          <h2 className="text-lg font-semibold">{l.empty}</h2>
          {manage && <p className="text-sm text-muted">{l.isolated}</p>}
        </div>
      ) : (
        <div className="grid min-w-0 items-start gap-5 min-[850px]:grid-cols-[minmax(240px,29%)_minmax(0,1fr)]">
          <aside aria-label={l.select} className={cardClass + ' min-w-0 overflow-hidden'}>
            <div className="relative border-b border-border p-3">
              <Search
                size={16}
                aria-hidden
                className="pointer-events-none absolute start-6 top-1/2 -translate-y-1/2 text-muted"
              />
              <input
                type="search"
                data-testid="fleet-search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className={inputSmClass + ' !ps-9'}
                placeholder={l.search}
                aria-label={l.search}
              />
            </div>
            <div className="max-h-60 space-y-1 overflow-auto p-2 min-[850px]:max-h-[65dvh]">
              {matching.map((site) => (
                <button
                  key={site.id}
                  type="button"
                  aria-pressed={site.id === active?.id}
                  disabled={!!locked}
                  data-testid={'fleet-site-' + site.id}
                  onClick={() => {
                    state.clear();
                    choose(site.id);
                  }}
                  className={
                    'block w-full min-w-0 rounded-xl border p-3 text-start transition-colors ' +
                    (site.id === active?.id
                      ? 'border-primary/30 bg-primary/5'
                      : 'border-transparent hover:bg-surface-muted')
                  }
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span
                      className={
                        'grid size-8 shrink-0 place-items-center rounded-lg ' +
                        (site.id === active?.id
                          ? 'bg-primary text-primary-foreground'
                          : 'bg-surface-muted text-muted')
                      }
                    >
                      {site.template === 'studio' ? (
                        <Boxes size={17} aria-hidden />
                      ) : (
                        <LayoutGrid size={16} aria-hidden />
                      )}
                    </span>
                    <span className="min-w-0 flex-1">
                      <bdi className="block truncate text-sm font-semibold" title={site.name}>
                        {site.name}
                      </bdi>
                      <bdi className="block truncate text-xs text-muted">
                        {site.domain || site.id}
                      </bdi>
                    </span>
                  </span>
                  <span className="mt-2.5 flex flex-wrap items-center gap-2">
                    <Health site={site} />
                    <span className="text-xs text-muted">
                      {site.template === 'studio' ? l.studio : l.journal}
                      {manage && site.cms_version && (
                        <>
                          {' '}
                          · <bdi>{site.cms_version}</bdi>
                        </>
                      )}
                    </span>
                  </span>
                </button>
              ))}
              {!matching.length && (
                <p className="py-4 text-center text-sm text-muted">{l.noResults}</p>
              )}
            </div>
          </aside>
          <div className="min-w-0 space-y-2">
            {locked && !modal && (
              <div role="status" className="flex items-center gap-2 text-sm text-muted">
                <LoaderCircle className="animate-spin" size={15} aria-hidden />
                {l.busy}
              </div>
            )}
            {active ? (
              <SitePanel site={active} state={state} key={active.id} />
            ) : (
              <div className={cardClass + ' p-12 text-center text-sm text-muted'}>
                <p>{unavailable ? l.denied : l.noResults}</p>
                <button
                  type="button"
                  onClick={reset}
                  className="mt-3 font-semibold text-primary hover:underline"
                >
                  {l.clear}
                </button>
              </div>
            )}
          </div>
        </div>
      )}
      {manage && modal === 'create' && (
        <NewSite
          close={close}
          state={state}
          created={(id) => {
            reset();
            choose(id);
            setModal(null);
          }}
        />
      )}
      {manage && modal === 'brand' && <BrandDialog state={state} close={() => setModal(null)} />}
    </div>
  );
}
