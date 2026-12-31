'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Globe2, RefreshCw, Search, SearchX, X } from 'lucide-react';
import { useAccess } from '@/lib/access';
import { useI18n } from '@/lib/i18n';
import { useContentTypes } from '@/lib/contentTypes';
import { Pager, totalLabel } from '@/components/LibraryControls';
import {
  alertError,
  btnSecondary,
  btnSmSecondary,
  cardClass,
  inputSmClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';
import Matrix, { signals, type Selected } from '@/components/translation-center/Matrix';
import { centerLabels } from '@/components/translation-center/labels';
import { needsReview, states, stateText, type State } from '@/components/translation-center/model';
import { useCenter } from '@/components/translation-center/useCenter';

type Filters = { q: string; locale: string; content_type: string; state: State | ''; page: number };
const empty: Filters = { q: '', locale: '', content_type: '', state: '', page: 1 };

function parameters(filters: Filters, id: string) {
  const params = new URLSearchParams();
  if (id) params.set('content_id', id);
  if (filters.q.trim()) params.set('q', filters.q.trim());
  if (filters.content_type) params.set('content_type', filters.content_type);
  if (filters.locale) params.set('locale', filters.locale);
  if (filters.state) params.set('state', filters.state);
  if (filters.page > 1) params.set('page', String(filters.page));
  return params;
}

export default function TranslationsPage() {
  const params = useSearchParams();
  const contentId = params.get('content_id')?.slice(0, 100) || '';
  return <CenterPage key={contentId} contentId={contentId} />;
}

function CenterPage({ contentId }: { contentId: string }) {
  const { t, locale } = useI18n();
  const { can } = useAccess();
  const l = centerLabels[locale];
  const params = useSearchParams();
  const { contentTypes } = useContentTypes();
  const [filters, setFilters] = useState<Filters>(() => ({
    q: params.get('q')?.slice(0, 200) || '',
    locale: params.get('locale')?.slice(0, 10) || '',
    content_type: params.get('content_type')?.slice(0, 100) || '',
    state: states.find((s) => s === params.get('state')) || '',
    page: Math.min(2_000_000_000, Math.max(1, parseInt(params.get('page') || '', 10) || 1)),
  }));
  const [term, setTerm] = useState(filters.q);
  const [selected, setSelected] = useState<Selected | null | undefined>();
  const results = useRef<HTMLHeadingElement>(null);
  const pendingJump = useRef<string | null>(null);
  const query = parameters(filters, contentId).toString();
  const { data, previous, busy, failed, refresh } = useCenter(query || 'page=1');
  const options = data || previous;
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 0;
  const hasFilters = filters.q || filters.locale || filters.content_type || filters.state;
  const languages = useMemo(
    () => data?.locales.filter((x) => !filters.locale || x.code === filters.locale) || [],
    [data, filters.locale]
  );
  const first = data?.items[0];
  // A direct link after saving takes the editor straight to the first changed language.
  const priority = contentId && first && data ? needsReview(first, languages) : [];
  const changed = priority.filter((x) => first?.translations[x.code]?.state === 'stale');
  const firstChanged =
    changed.find((x) => x.code === locale) ||
    changed.find((x) => x.code === 'en') ||
    changed[0] ||
    priority[0];
  const opened =
    selected === undefined && firstChanged && first
      ? { id: first.id, code: firstChanged.code }
      : (selected ?? null);
  const label = (key: State) => stateText(key, l, t);

  useEffect(() => {
    if (filters.q === term) return;
    const timer = window.setTimeout(() => {
      setFilters((prev) => ({ ...prev, q: term, page: 1 }));
      setSelected(null);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [term, filters.q]);

  useEffect(() => {
    if (pages && filters.page > pages) setFilters((prev) => ({ ...prev, page: pages }));
  }, [filters.page, pages]);

  useEffect(() => {
    // Restore the filtered list when coming back from the translation form.
    if (window.location.search.slice(1) !== query) {
      window.history.replaceState(null, '', window.location.pathname + (query ? '?' + query : ''));
    }
  }, [query]);

  function filter(patch: Partial<Filters>) {
    setSelected(null);
    setFilters((prev) => ({ ...prev, q: term, page: 1, ...patch }));
  }

  function goToPage(page: number) {
    const target = term === filters.q ? page : 1;
    pendingJump.current = parameters({ ...filters, q: term, page: target }, contentId).toString();
    filter({ page: target });
  }

  // The loading placeholder is too short to keep the results heading at the top.
  // Only scroll once the requested page has rendered, never on a filter edit or refresh.
  useLayoutEffect(() => {
    if (pendingJump.current === null) return;
    if (pendingJump.current !== query || term !== filters.q || failed) {
      pendingJump.current = null;
      return;
    }
    if (!data) return;
    pendingJump.current = null;
    results.current?.focus({ preventScroll: true });
    results.current?.scrollIntoView({ block: 'start' });
  }, [data, failed, filters, query, term]);

  const summary = states.filter(
    (s) =>
      s === 'stale' ||
      s === 'published' ||
      s === 'missing' ||
      s === filters.state ||
      !!options?.counts[s]
  );
  return (
    <div className="min-w-0 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <h1 className={pageTitleClass}>{l.title}</h1>
          <p className={pageDescriptionClass}>{l.subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={btnSecondary}
            onClick={refresh}
            data-testid="translation-refresh"
            disabled={busy}
          >
            <RefreshCw size={16} className={busy ? 'motion-safe:animate-spin' : ''} aria-hidden />
            {t('dashboard.refresh')}
          </button>
          {can('locales:manage') && (
            <Link href="/settings/locales" className={btnSecondary}>
              <Globe2 size={17} aria-hidden />
              {t('locales.title')}
            </Link>
          )}
        </div>
      </div>
      {contentId && (
        <Link
          className="inline-flex items-center gap-2 text-sm font-semibold text-primary hover:underline"
          href="/translations"
        >
          <ArrowLeft size={16} aria-hidden className="rtl:rotate-180" />
          {l.back}
        </Link>
      )}
      {failed && (
        <div role="alert" className={alertError}>
          {l.error}
        </div>
      )}
      {options && !options.locales.length ? (
        <div className={cardClass + ' flex flex-col items-center gap-3 p-10 text-center'}>
          <Globe2 className="text-primary" aria-hidden />
          <p>{t('translations.noLanguages')}</p>
          {can('locales:manage') && (
            <Link href="/settings/locales" className="text-sm font-semibold text-primary">
              {t('translations.configureLanguages')}
            </Link>
          )}
        </div>
      ) : (
        <>
          <div
            role="group"
            aria-label={t('translations.title')}
            className={cardClass + ' flex flex-wrap overflow-hidden'}
          >
            {summary.map((s) => {
              const { tone, icon: Icon } = signals[s];
              const active = filters.state === s;
              return (
                <button
                  type="button"
                  key={s}
                  aria-pressed={active}
                  onClick={() => filter({ state: active ? '' : s })}
                  className={
                    (summary.length === 4 ? 'flex-[1_1_48%] ' : 'flex-[1_1_32%] ') +
                    'flex min-w-0 flex-col items-center gap-1.5 border-b-2 px-1.5 py-3 text-center transition-colors hover:bg-surface-muted focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring sm:flex-[1_1_9rem] sm:flex-row sm:gap-3 sm:px-5 sm:py-4 sm:text-start ' +
                    (active ? 'border-primary bg-primary/5' : 'border-transparent')
                  }
                >
                  <span
                    className={
                      'inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl sm:h-10 sm:w-10 ' +
                      tone
                    }
                  >
                    <Icon size={21} strokeWidth={2} aria-hidden />
                  </span>
                  <span className="min-w-0">
                    <span
                      data-testid={'translation-count-' + s}
                      className="block text-2xl font-semibold leading-7 tracking-tight tabular-nums"
                    >
                      {options ? options.counts[s].toLocaleString(locale) : '—'}
                    </span>
                    <span className="block break-words text-xs font-medium leading-5 text-muted">
                      {label(s)}
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
          <section
            aria-label={l.entries}
            aria-busy={busy}
            className={cardClass + ' min-w-0 overflow-clip'}
          >
            <div className="flex flex-wrap items-center gap-2 border-b border-border p-4">
              <label className="relative min-w-0 flex-[2_1_14rem]">
                <Search
                  size={16}
                  aria-hidden
                  className="pointer-events-none absolute start-3 top-1/2 -translate-y-1/2 text-muted"
                />
                <input
                  type="search"
                  className={inputSmClass + ' !ps-9'}
                  value={term}
                  maxLength={200}
                  aria-label={l.search}
                  placeholder={l.search}
                  data-testid="translation-search"
                  onChange={(e) => setTerm(e.target.value)}
                />
              </label>
              <select
                className={inputSmClass + ' min-w-0 flex-[1_1_9rem]'}
                data-testid="translation-type"
                aria-label={t('content.typeFilter')}
                value={filters.content_type}
                onChange={(e) => filter({ content_type: e.target.value })}
              >
                <option value="">{l.types}</option>
                {options?.content_types.map((type) => (
                  <option key={type} value={type}>
                    {contentTypes.find((c) => c.name === type)?.label || type}
                  </option>
                ))}
              </select>
              <select
                className={inputSmClass + ' min-w-0 flex-[1_1_9rem]'}
                aria-label={t('locales.title')}
                data-testid="translation-locale"
                value={filters.locale}
                onChange={(e) => filter({ locale: e.target.value })}
              >
                <option value="">{l.languages}</option>
                {options?.locales.map((x) => (
                  <option key={x.code} value={x.code}>
                    {x.native_name || x.name}
                  </option>
                ))}
              </select>
              <select
                className={inputSmClass + ' min-w-0 flex-[1_1_10rem]'}
                aria-label={t('content.colStatus')}
                data-testid="translation-state"
                value={filters.state}
                onChange={(e) => filter({ state: e.target.value as Filters['state'] })}
              >
                <option value="">{l.all}</option>
                {states.map((state) => (
                  <option key={state} value={state}>
                    {label(state)}
                  </option>
                ))}
              </select>
              {hasFilters && (
                <button
                  className="rounded-md p-2 text-muted hover:bg-surface-muted hover:text-foreground"
                  type="button"
                  onClick={() => {
                    setTerm('');
                    filter(empty);
                  }}
                  aria-label={l.clear}
                  title={l.clear}
                >
                  <X size={18} aria-hidden />
                </button>
              )}
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
              <h2
                ref={results}
                tabIndex={-1}
                className="flex scroll-mt-20 items-center gap-2 font-semibold"
              >
                {l.entries}{' '}
                {options && (
                  <span className={totalLabel}>{options.total.toLocaleString(locale)}</span>
                )}
              </h2>
              {options?.default_locale && (
                <span className="text-xs text-muted">
                  {t('locales.defaultBadge')} · <bdi>{options.default_locale.native_name}</bdi>
                </span>
              )}
              {pages > 1 && (
                <form
                  key={filters.page}
                  className="flex items-center gap-2 text-sm"
                  onSubmit={(event) => {
                    event.preventDefault();
                    const page = Number(new FormData(event.currentTarget).get('page'));
                    if (Number.isInteger(page) && page >= 1 && page <= pages) goToPage(page);
                  }}
                >
                  <input
                    type="number"
                    inputMode="numeric"
                    name="page"
                    required
                    min={1}
                    max={pages}
                    defaultValue={filters.page}
                    className={inputSmClass + ' !w-24 text-center tabular-nums'}
                    aria-label={l.jump}
                    data-testid="translation-page"
                  />
                  <span className="text-muted tabular-nums">/ {pages.toLocaleString(locale)}</span>
                  <button
                    className={btnSmSecondary + ' min-h-10'}
                    type="submit"
                    aria-label={l.jump}
                    title={l.jump}
                  >
                    <ArrowRight size={16} aria-hidden className="rtl:rotate-180" />
                  </button>
                </form>
              )}
            </div>
            {data ? (
              data.items.length ? (
                <Matrix
                  rows={data.items}
                  contentTypes={contentTypes}
                  languages={languages}
                  filter={filters.state}
                  selected={opened}
                  select={setSelected}
                />
              ) : (
                <div
                  role="status"
                  className="flex flex-col items-center gap-3 p-12 text-sm text-muted"
                >
                  <SearchX size={26} aria-hidden />
                  {l.empty}
                </div>
              )
            ) : (
              !failed && (
                <div role="status" className="p-12 text-center text-sm text-muted">
                  {t('translations.loading')}
                </div>
              )
            )}
            <Pager page={filters.page} pages={pages} setPage={goToPage} />
          </section>
        </>
      )}
    </div>
  );
}
