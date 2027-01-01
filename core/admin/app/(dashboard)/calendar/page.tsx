'use client';

import Link from 'next/link';
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from 'react';
import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock3,
  GripVertical,
  RefreshCw,
  X,
} from 'lucide-react';

import { apiFetch } from '@/lib/api';
import { useAccess } from '@/lib/access';
import { useI18n } from '@/lib/i18n';
import { dateTimeLocalToIso, isoToDateTimeLocal } from '@/lib/scheduling';
import { labels } from '@/components/editor-tools/labels';
import { labels as checkLabels } from '@/components/site-audit/labels';
import { PageSearch } from '@/components/LibraryControls';
import {
  alertError,
  alertSuccess,
  btnPrimary,
  btnSecondary,
  btnSmDanger,
  btnSmSecondary,
  cardClass,
  cardTitleClass,
  checkboxClass,
  inputClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

type Event = 'publish' | 'unpublish' | 'revision' | 'published';
type Item = {
  id: string;
  slug: string;
  type: string;
  title: string;
  event: Event;
  at: string | null;
  version: number;
  revision_id?: string;
  number?: number;
  lock?: number;
  editable: boolean;
  cancelable: boolean;
};
type Entry = { item: Item; input: string };
type Page = { items: Item[]; more: boolean };
const mime = 'application/x-mdhaps-calendar';
const colors = {
  publish: 'bg-primary/10 text-primary border-primary/40',
  unpublish: 'bg-warning/10 text-warning border-warning/40',
  published: 'bg-surface-muted text-muted border-border-strong',
  revision: 'bg-success/10 text-success border-success/40',
};
const dayKey = (date: Date) => isoToDateTimeLocal(date.toISOString()).slice(0, 10);
const key = (item: Item) => item.id + '-' + item.event;

// Each panel owns its request. Moving through the unscheduled queue must not
// fetch every previous page again or clear events already visible on the grid.
function useCalendarPages(query: string, refresh: number) {
  const [page, setPage] = useState<Page & { number: number }>();
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const active = useRef<AbortController | null>(null);
  const load = useCallback(
    async (number: number, append = false) => {
      active.current?.abort();
      const ctrl = new AbortController();
      active.current = ctrl;
      setLoading(true);
      setFailed(false);
      try {
        const response = await apiFetch('/api/calendar?' + query + '&page=' + number, {
          cache: 'no-store',
          signal: ctrl.signal,
        });
        if (!response.ok) throw Error();
        const data: Page = await response.json();
        if (ctrl.signal.aborted) return;
        setPage((previous) => {
          if (!append || !previous) return { ...data, number };
          // Another editor can move an entry across the page boundary.
          const items = new Map(previous.items.map((item) => [key(item), item]));
          for (const item of data.items) items.set(key(item), item);
          return { items: [...items.values()], more: data.more, number };
        });
      } catch {
        if (!ctrl.signal.aborted) setFailed(true);
      } finally {
        if (!ctrl.signal.aborted) setLoading(false);
      }
    },
    [query]
  );

  useEffect(() => {
    setPage(undefined);
    void load(1);
    return () => active.current?.abort();
  }, [load, refresh]);
  return { page, load, loading, failed };
}

function Calendar({ today }: { today: Date }) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const { can } = useAccess();
  const names: Record<Event, string> = {
    publish: l.publish,
    unpublish: l.unpublish,
    published: t('common.published'),
    revision: t('editorial.approved'),
  };
  const [month, setMonth] = useState(today);
  const [refresh, setRefresh] = useState(0);
  const [planned, setPlanned] = useState(false);
  const [search, setSearch] = useState('');
  const [term, setTerm] = useState('');
  const [success, setSuccess] = useState(false);
  const [entry, setEntry] = useState<Entry>();
  const [hover, setHover] = useState('');
  const dragged = useRef<{ item: Item; marker: string } | null>(null);
  const first = new Date(month.getFullYear(), month.getMonth(), 1);
  const offset = (first.getDay() + 6) % 7;
  const at = (index: number) => new Date(first.getFullYear(), first.getMonth(), 1 - offset + index);
  const days = Array.from({ length: 42 }, (_, index) => at(index));
  const start = days[0].toISOString(),
    end = at(42).toISOString();
  const { zone, weekday, dateName, time, formatMonth } = useMemo(
    () => ({
      zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      weekday: new Intl.DateTimeFormat(locale, { weekday: 'short' }),
      dateName: new Intl.DateTimeFormat(locale, { dateStyle: 'full' }),
      time: new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit' }),
      formatMonth: new Intl.DateTimeFormat(locale, { year: 'numeric', month: 'long' }),
    }),
    [locale]
  );
  const current = dayKey(today);
  const reload = () => {
    setRefresh((x) => x + 1);
    setSuccess(false);
  };
  const go = (date: Date) => {
    setMonth(date);
    setSuccess(false);
  };

  useEffect(() => {
    const timer = setTimeout(() => setTerm(search.trim()), search ? 300 : 0);
    return () => clearTimeout(timer);
  }, [search]);
  const events = useCalendarPages(
    new URLSearchParams({ start, end, q: term, planned: String(planned) }).toString(),
    refresh
  );
  // Unscheduled entries are independent of the displayed month. Supply a
  // stable valid interval for the calendar API while this view is mounted.
  const queue = useCalendarPages(
    new URLSearchParams({
      start: today.toISOString(),
      end: new Date(today.getTime() + 86_400_000).toISOString(),
      q: term,
      queue: 'true',
      limit: '6',
    }).toString(),
    refresh
  );
  const grouped = useMemo(() => {
    const byDay = new Map<string, Item[]>();
    for (const item of events.page?.items || []) {
      const day = isoToDateTimeLocal(item.at).slice(0, 10);
      const items = byDay.get(day);
      if (items) items.push(item);
      else byDay.set(day, [item]);
    }
    for (const items of byDay.values()) items.sort((a, b) => Date.parse(a.at!) - Date.parse(b.at!));
    return byDay;
  }, [events.page]);
  function open(item: Item, day?: string) {
    const value = isoToDateTimeLocal(item.at);
    const fallback = new Date(Date.now() + 3600000);
    fallback.setMinutes(0, 0, 0);
    const input = day
      ? day + 'T' + (value.slice(11) || '09:00:00')
      : value || isoToDateTimeLocal(fallback.toISOString());
    setEntry({ item, input });
    setSuccess(false);
  }
  function card(item: Item, queued = false) {
    const label = names[item.event] + (item.number ? ' #' + item.number : '');
    const hour = item.at ? time.format(new Date(item.at)) : '';
    return (
      <button
        key={key(item)}
        type="button"
        draggable={item.editable}
        data-testid={'calendar-item-' + item.event + '-' + item.type + '-' + item.slug}
        aria-label={[label, hour, item.title].join(' ')}
        title={[label, hour, item.title].join(' ')}
        onClick={() => open(item)}
        onDragStart={(e) => {
          if (!item.editable) return;
          // WebKit may expose only plain text during a drag. Transfer a one-use
          // marker rather than the article ID, even when dropped outside the app.
          const marker = crypto.getRandomValues(new Uint32Array(4)).join('-');
          dragged.current = { item, marker };
          e.dataTransfer.effectAllowed = 'move';
          e.dataTransfer.setData(mime, marker);
          e.dataTransfer.setData('text/plain', marker);
        }}
        onDragEnd={() => {
          dragged.current = null;
          setHover('');
        }}
        className={[
          'rounded-lg border-s-2 text-start text-xs px-2 py-1.5 min-w-0 hover:ring-1 hover:ring-current',
          queued ? 'w-full min-h-14' : 'w-full',
          item.editable ? 'cursor-grab active:cursor-grabbing' : 'cursor-pointer',
          colors[item.event],
        ].join(' ')}
      >
        <span className="flex items-center gap-1 text-[11px]">
          {item.editable && (
            <GripVertical className="hidden shrink-0 md:block" aria-hidden size={12} />
          )}
          {hour && <span className="shrink-0 font-semibold tabular-nums">{hour}</span>}
          <span className="truncate">{label}</span>
        </span>
        <span className="mt-0.5 block truncate font-semibold text-foreground">
          <bdi>{item.title}</bdi>
        </span>
      </button>
    );
  }
  function drop(e: DragEvent, day: string) {
    const drag = dragged.current;
    if (!drag) return;
    const marker = e.dataTransfer.getData(mime) || e.dataTransfer.getData('text/plain');
    if (marker !== drag.marker) return;
    e.preventDefault();
    setHover('');
    dragged.current = null;
    open(drag.item, day);
  }
  const candidates = queue.page;
  const moreButton = events.page?.more && (
    <button
      type="button"
      className={btnSmSecondary}
      disabled={events.loading}
      onClick={() => events.page && events.load(events.page.number + 1, true)}
    >
      {events.loading ? t('common.loading') : l.more}
    </button>
  );
  return (
    <div className="min-w-0 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h1 className={pageTitleClass}>{l.calendar}</h1>
          <p className={pageDescriptionClass}>{can('content:publish') ? l.hint : l.readOnly}</p>
        </div>
        <Link href="/content/work" className={btnSecondary}>
          {t('editorial.inbox')}
        </Link>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <button
            type="button"
            aria-label={t('common.previous')}
            className={btnSmSecondary}
            onClick={() => go(new Date(month.getFullYear(), month.getMonth() - 1, 1))}
          >
            <ChevronLeft size={18} className="rtl:rotate-180" />
          </button>
          <h2 aria-live="polite" className="min-w-0 text-center text-lg font-semibold">
            {formatMonth.format(month)}
          </h2>
          <button
            type="button"
            aria-label={t('common.next')}
            className={btnSmSecondary}
            onClick={() => go(new Date(month.getFullYear(), month.getMonth() + 1, 1))}
          >
            <ChevronRight size={18} className="rtl:rotate-180" />
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="me-1 flex items-center gap-1 text-xs text-muted">
            <Clock3 size={14} />
            {zone}
          </span>
          <button type="button" className={btnSmSecondary} onClick={() => go(new Date())}>
            <CalendarDays size={15} />
            {l.today}
          </button>
          <button
            type="button"
            className={btnSmSecondary}
            aria-label={t('dashboard.refresh')}
            onClick={reload}
          >
            <RefreshCw size={15} />
          </button>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <PageSearch
          label={checkLabels[locale].search}
          query={search}
          onChange={(value) => setSearch(value.slice(0, 255))}
        />
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className={checkboxClass}
            data-testid="calendar-planned"
            checked={planned}
            onChange={(e) => setPlanned(e.target.checked)}
          />
          {l.planned}
        </label>
      </div>
      {(queue.failed || events.failed) && (
        <p className={alertError} role="alert">
          {l.loadFail}
        </p>
      )}
      {success && (
        <p className={alertSuccess} role="status">
          {l.changed}
        </p>
      )}
      {((events.loading && !events.page) || (queue.loading && !candidates)) && (
        <p className="text-muted" role="status">
          {t('common.loading')}
        </p>
      )}
      {candidates && (candidates.items.length > 0 || candidates.number > 1) && (
        <section
          className={cardClass + ' min-w-0 p-4'}
          data-testid="calendar-queue"
          aria-busy={queue.loading}
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 className={cardTitleClass}>{l.queue}</h3>
            {(candidates.number > 1 || candidates.more) && (
              <div className="inline-flex items-center gap-2">
                <button
                  type="button"
                  className={btnSmSecondary}
                  aria-label={t('common.previous') + ' · ' + l.queue}
                  data-testid="calendar-queue-previous"
                  disabled={queue.loading || candidates.number === 1}
                  onClick={() => queue.load(candidates.number - 1)}
                >
                  <ChevronLeft size={16} className="rtl:rotate-180" />
                </button>
                <span aria-live="polite" className="text-sm tabular-nums">
                  {candidates.number.toLocaleString(locale)}
                </span>
                <button
                  type="button"
                  className={btnSmSecondary}
                  aria-label={t('common.next') + ' · ' + l.queue}
                  data-testid="calendar-queue-next"
                  disabled={queue.loading || !candidates.more}
                  onClick={() => queue.load(candidates.number + 1)}
                >
                  <ChevronRight size={16} className="rtl:rotate-180" />
                </button>
              </div>
            )}
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
            {candidates.items.map((item) => card(item, true))}
          </div>
          {!candidates.items.length && <p className="text-sm text-muted">{t('editorial.empty')}</p>}
        </section>
      )}
      {events.page && (
        <>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            {(Object.keys(names) as Event[]).map((type) => (
              <span className={'rounded-md border-s-2 px-2 py-1 ' + colors[type]} key={type}>
                {names[type]}
              </span>
            ))}
            {moreButton}
          </div>
          <section data-testid="calendar-grid" className={cardClass + ' overflow-hidden'}>
            <div className="hidden grid-cols-7 border-b border-border bg-surface-muted text-center text-xs font-semibold text-muted md:grid">
              {days.slice(0, 7).map((d) => (
                <span className="p-3" key={dayKey(d)}>
                  {weekday.format(d)}
                </span>
              ))}
            </div>
            <div className="grid grid-cols-1 bg-border gap-px md:grid-cols-7">
              {days.map((d) => {
                const day = dayKey(d),
                  active = d.getMonth() === month.getMonth(),
                  items = grouped.get(day) || [];
                return (
                  <section
                    aria-label={dateName.format(d)}
                    key={day}
                    data-testid={'calendar-day-' + day}
                    onDragOver={(e) => {
                      if (
                        dragged.current &&
                        (e.dataTransfer.types.includes(mime) ||
                          e.dataTransfer.types.includes('text/plain'))
                      ) {
                        e.preventDefault();
                        e.dataTransfer.dropEffect = 'move';
                        setHover(day);
                      }
                    }}
                    onDragLeave={(e) => {
                      if (
                        !(e.relatedTarget instanceof Node) ||
                        !e.currentTarget.contains(e.relatedTarget)
                      )
                        setHover('');
                    }}
                    onDrop={(e) => drop(e, day)}
                    className={[
                      'min-w-0 space-y-1 p-2 md:min-h-28',
                      items.length || day === current ? 'block' : 'hidden md:block',
                      hover === day ? 'ring-2 ring-inset ring-primary' : '',
                      active ? 'bg-surface' : 'bg-surface-muted',
                    ].join(' ')}
                  >
                    <time
                      dateTime={day}
                      className={
                        'flex min-h-6 w-fit items-center rounded-full px-2 text-xs font-semibold ' +
                        (day === current
                          ? 'bg-primary text-primary-foreground'
                          : active
                            ? ''
                            : 'text-muted')
                      }
                    >
                      <span className="hidden md:inline">{d.getDate().toLocaleString(locale)}</span>
                      <span className="md:hidden">{dateName.format(d)}</span>
                    </time>
                    {items.length > 0 && (
                      <div className="max-h-64 space-y-1 overflow-y-auto p-0.5">
                        {items.map((item) => card(item))}
                      </div>
                    )}
                  </section>
                );
              })}
            </div>
            {events.page.items.length === 0 && (
              <p className="p-4 text-center text-sm text-muted" role="status">
                {term ? checkLabels[locale].noResults : t('editorial.empty')}
              </p>
            )}
          </section>
          {moreButton}
        </>
      )}
      {entry && (
        <Schedule
          entry={entry}
          label={names[entry.item.event]}
          zone={zone}
          close={() => setEntry(undefined)}
          saved={(date) => {
            setEntry(undefined);
            setSuccess(true);
            setRefresh((n) => n + 1);
            if (date) setMonth(date);
          }}
        />
      )}
    </div>
  );
}

function Schedule({
  entry,
  label,
  zone,
  close,
  saved,
}: {
  entry: Entry;
  label: string;
  zone: string;
  close: () => void;
  saved: (when: Date | null) => void;
}) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const ref = useRef<HTMLDialogElement>(null);
  const { item } = entry;
  const [input, setInput] = useState(entry.input);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [cancel, setCancel] = useState(false);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  async function save() {
    if (busy) return;
    const at = cancel ? null : dateTimeLocalToIso(input);
    if (
      !cancel &&
      (!at ||
        Date.parse(at) <= Date.now() ||
        isoToDateTimeLocal(at).slice(0, 16) !== input.slice(0, 16))
    ) {
      setError(l.invalid);
      return;
    }
    setBusy(true);
    setError('');
    try {
      const response = await apiFetch('/api/calendar/' + encodeURIComponent(item.id), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          event: item.event,
          expected_version: item.version,
          revision_id: item.revision_id,
          lock: item.lock,
          at,
        }),
      });
      if (!response.ok)
        throw Error(
          response.status === 409
            ? l.conflict
            : response.status === 422
              ? l.invalid
              : response.status === 403
                ? t('access.denied')
                : t('editorial.failed')
        );
      saved(at ? new Date(at) : null);
    } catch (e) {
      setError(e instanceof Error ? e.message : t('editorial.failed'));
      setBusy(false);
    }
  }
  const target =
    '/content/' +
    (item.event === 'revision' ? 'work' : 'edit') +
    '?' +
    new URLSearchParams({ type: item.type, slug: item.slug });
  return (
    <dialog
      ref={ref}
      aria-labelledby="schedule-heading"
      className="m-auto max-h-[85dvh] w-[min(92vw,27rem)] rounded-2xl border border-border bg-surface p-5 text-foreground shadow-xl backdrop:bg-black/45"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <div className="space-y-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="text-sm text-muted">
              {label}
              {item.number ? ' #' + item.number : ''}
            </div>
            <h3 className={cardTitleClass + ' break-words'} id="schedule-heading">
              {item.title}
            </h3>
          </div>
          <button
            type="button"
            aria-label={t('common.close')}
            onClick={close}
            disabled={busy}
            className={btnSmSecondary}
          >
            <X size={16} />
          </button>
        </div>
        {item.at && (
          <p className="text-sm text-muted">
            {new Date(item.at).toLocaleString(locale)} · {zone}
          </p>
        )}
        {item.editable && !cancel && (
          <label className={labelClass}>
            {l.time} · {zone}
            <input
              type="datetime-local"
              step={1}
              data-testid="calendar-time"
              className={inputClass + ' mt-1.5 min-w-0 max-w-full'}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={busy}
            />
          </label>
        )}
        {!item.editable && item.event !== 'published' && (
          <p className="text-sm text-muted">{l.locked}</p>
        )}
        {cancel && <p>{l.cancel}</p>}
        {error && (
          <div className={alertError} role="alert">
            {error}
          </div>
        )}
        <div className="flex flex-wrap items-center gap-2">
          {item.cancelable && !cancel && (
            <button
              type="button"
              disabled={busy}
              className={btnSmDanger}
              onClick={() => {
                setCancel(true);
                setError('');
              }}
            >
              {t('editorial.cancel')}
            </button>
          )}
          {!busy && (
            <Link href={target} className={btnSmSecondary}>
              {item.event === 'revision' ? t('editorial.work') : t('content.title')}
            </Link>
          )}
        </div>
        {(item.editable || cancel) && (
          <div className="flex flex-wrap items-center justify-end gap-2">
            <button
              type="button"
              className={btnSecondary}
              disabled={busy}
              onClick={() => (cancel ? setCancel(false) : close())}
            >
              {t('common.cancel')}
            </button>
            <button
              type="button"
              disabled={busy}
              className={btnPrimary}
              data-testid="calendar-save"
              onClick={save}
            >
              {busy ? t('common.saving') : cancel ? t('editorial.cancel') : t('common.save')}
            </button>
          </div>
        )}
      </div>
    </dialog>
  );
}

export default function CalendarPage() {
  const [today, setToday] = useState<Date>();
  useEffect(() => setToday(new Date()), []);
  return today ? <Calendar today={today} /> : null;
}
