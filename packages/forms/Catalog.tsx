import { useEffect, useState, type SelectHTMLAttributes } from 'react';

import { catalogCopy } from './catalogCopy';
import { copy } from './copy';
import {
  localized,
  type CatalogPage,
  type Field,
  type Locale,
  type Offer,
  type Option,
} from './schema';

export type Catalog = { endpoint: string; version: number; locale: Locale };

export async function readOptions(
  { endpoint, version, locale }: Catalog,
  kind: string,
  signal: AbortSignal,
  args: { q?: string; cursor?: string; selected?: string }
): Promise<CatalogPage> {
  const query = new URLSearchParams({ locale, kind, version: String(version) });
  for (const [key, value] of Object.entries(args)) if (value) query.set(key, value);
  const response = await fetch(endpoint + '/options?' + query, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]),
    credentials: 'omit',
    cache: 'no-store',
    referrerPolicy: 'no-referrer',
    redirect: 'error',
  });
  if (!response.ok) throw new Error('Options HTTP ' + response.status);
  const page: CatalogPage = await response.json();
  if (
    !Array.isArray(page?.options) ||
    page.options.length > 50 ||
    (page.has_more && (!page.next_cursor || page.next_cursor === args.cursor))
  )
    throw new Error('Invalid catalogue');
  return page;
}

type Props = {
  attrs: SelectHTMLAttributes<HTMLSelectElement> & { id: string };
  catalog: Catalog;
  field: Field;
  initial: Field;
  choice: string;
  refresh: number;
  onChoose: (value: string, option?: Option) => void;
};

export function CatalogSelect({
  attrs,
  catalog,
  field,
  initial,
  choice,
  onChoose,
  refresh,
}: Props) {
  const { endpoint, locale, version } = catalog;
  const labels = catalogCopy[locale];
  const [query, setQuery] = useState('');
  const [cursor, setCursor] = useState('');
  const [attempt, retry] = useState(0);
  const [busy, setBusy] = useState(!!refresh);
  const [failed, setFailed] = useState(false);
  const [page, setPage] = useState<CatalogPage>({
    options: refresh ? [] : initial.options,
    has_more: !refresh && !!initial.has_more,
    next_cursor: initial.next_cursor || null,
  });
  const term = query.trim();
  useEffect(() => {
    if (!term && !cursor && !refresh) return;
    const ctrl = new AbortController();
    const start = async () => {
      try {
        const result = await readOptions({ endpoint, locale, version }, field.type, ctrl.signal, {
          q: term,
          cursor,
        });
        if (ctrl.signal.aborted) return;
        setPage((previous) => {
          if (!cursor) return result;
          const known = new Set(previous.options.map((item) => item.value));
          return {
            ...result,
            options: [
              ...previous.options,
              ...result.options.filter((item) => !known.has(item.value)),
            ],
          };
        });
      } catch {
        if (!ctrl.signal.aborted) setFailed(true);
      } finally {
        if (!ctrl.signal.aborted) setBusy(false);
      }
    };
    const timer = setTimeout(start, term && !cursor ? 250 : 0);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [endpoint, locale, version, field.type, term, cursor, attempt, refresh]);

  // A background search must never replace the terms the visitor selected.
  const chosen = field.options.find((item) => item.value === choice);
  const compared = new Map(
    field.options.filter((item) => item.offer?.previous).map((item) => [item.value, item])
  );
  const results = compared.size
    ? page.options.map((item) => compared.get(item.value) || item)
    : page.options;
  const options = chosen ? [chosen, ...results.filter((item) => item.value !== choice)] : results;
  const search = initial.options.length > 1 || initial.has_more || page.has_more || term || refresh;
  function changeQuery(value: string) {
    setQuery(value);
    if (value.trim() === term) return;
    setCursor('');
    setFailed(false);
    setBusy(!!value.trim() || !!refresh);
    setPage(
      !value.trim() && !refresh
        ? {
            options: initial.options,
            has_more: !!initial.has_more,
            next_cursor: initial.next_cursor || null,
          }
        : { options: [], has_more: false, next_cursor: null }
    );
  }
  return (
    <div className="mf-catalog">
      {!!search && (
        <input
          id={attrs.id + '-search'}
          className="mf-input mf-search"
          type="search"
          dir="auto"
          autoComplete="off"
          placeholder={labels.search}
          aria-label={labels.search + ' · ' + localized(field.label, locale)}
          aria-controls={attrs.id}
          maxLength={100}
          data-testid={'public-search-' + field.key}
          value={query}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.nativeEvent.isComposing) event.preventDefault();
          }}
          onChange={(event) => changeQuery(event.currentTarget.value)}
        />
      )}
      <select
        {...attrs}
        className="mf-input"
        value={choice}
        onChange={(event) => {
          const value = event.currentTarget.value;
          onChoose(
            value,
            options.find((item) => item.value === value)
          );
        }}
      >
        <option value="">
          {options.length || busy ? copy[locale].select : copy[locale].empty}
        </option>
        {options.map((option) => (
          <option key={option.value} value={option.value} disabled={option.unavailable}>
            {localized(option.label, locale)}
            {option.unavailable && ' · ' + labels.selectAgain}
          </option>
        ))}
      </select>
      {!!search && (
        <div className="mf-catalog-tools">
          <span className={failed ? 'mf-error' : 'mf-hint'} role="status">
            {busy
              ? labels.pending
              : failed
                ? labels.searchFailed
                : !page.options.length
                  ? labels.noResults
                  : labels.matches +
                    ' · ' +
                    new Intl.NumberFormat(locale).format(page.options.length) +
                    (page.has_more ? '+' : '')}
          </span>
          {failed ? (
            <button
              type="button"
              className="mf-more"
              onClick={() => {
                setFailed(false);
                setBusy(true);
                retry((value) => value + 1);
              }}
            >
              {copy[locale].retry}
            </button>
          ) : (
            page.has_more && (
              <button
                type="button"
                className="mf-more"
                data-testid={'public-more-' + field.key}
                disabled={busy}
                onClick={() => {
                  setCursor(page.next_cursor || '');
                  setBusy(true);
                }}
              >
                {labels.more}
              </button>
            )
          )}
        </div>
      )}
    </div>
  );
}

function Description({ offer }: { offer: Offer }) {
  return (
    <bdi>
      {offer.title}
      {offer.duration && ' · ' + offer.duration}
    </bdi>
  );
}

export function Terms({
  id,
  field,
  offer,
  locale,
}: {
  id: string;
  field: Field;
  offer: Offer;
  locale: Locale;
}) {
  const labels = catalogCopy[locale];
  if (!offer.previous) {
    return offer.duration ? (
      <span
        className="mf-hint"
        id={id + '-offer'}
        role="status"
        data-testid={'public-offer-' + field.key}
      >
        {copy[locale].offerDuration} · <bdi>{offer.duration}</bdi>
      </span>
    ) : null;
  }
  return (
    <div className="mf-terms" data-testid={'public-offer-' + field.key}>
      <div id={id + '-offer'} role="alert">
        <strong>{labels.changed}</strong>
        <dl>
          <dt>{labels.before}</dt>
          <dd>
            <Description offer={offer.previous} />
          </dd>
          <dt>{labels.now}</dt>
          <dd>
            <Description offer={offer} />
          </dd>
        </dl>
      </div>
      <label className="mf-check">
        <input
          type="checkbox"
          key={offer.token}
          required
          id={id + '-confirm'}
          name={id + '-confirm'}
          aria-describedby={id + '-offer'}
          data-testid={'public-confirm-' + field.key}
        />
        {labels.accept}
      </label>
    </div>
  );
}
