'use client';

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { CheckCheck, MessageSquarePlus, MessageSquareText, RefreshCw } from 'lucide-react';

import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import { alertError, btnPrimary, btnSmSecondary, inputClass, labelClass } from '@/components/ui';
import { labels } from './labels';

type Note = { body: string; author: string | null; created_at: string };
type Thread = Note & {
  id: string;
  lock: number;
  path: string;
  current_path?: string | null;
  source_version: number;
  block_type: string | null;
  revision_id: string | null;
  revision_number: number | null;
  resolved_at: string | null;
  resolved_by: string | null;
  can_resolve: boolean;
  replies: Note[];
};
type Page = {
  source_version: number;
  targets: { path: string; label: string }[];
  items: Thread[];
  more: boolean;
};
type Props = {
  children: ReactNode;
  contentId: string;
  version: number;
  revision?: string;
  language?: string;
  dirty: boolean;
};
const ChooseTarget = createContext<((path: string) => void) | null>(null);

export function DiscussionTarget({ path }: { path: string }) {
  const choose = useContext(ChooseTarget);
  const { locale } = useI18n();
  if (!choose) return null;
  const label = labels[locale].discussion + ' · ' + path;
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      data-testid={'discuss-' + path}
      onClick={() => choose(path)}
      className="float-end ms-1 rounded-md p-1 text-muted hover:bg-surface-muted hover:text-primary focus-visible:ring-2 focus-visible:ring-primary"
    >
      <MessageSquarePlus size={16} aria-hidden />
    </button>
  );
}

export function Discussions({
  children,
  contentId,
  version,
  revision,
  language = '',
  dirty,
}: Props) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const root = useRef<HTMLDivElement>(null);
  const details = useRef<HTMLDetailsElement>(null);
  const target = useRef<HTMLSelectElement>(null);
  const [open, setOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [selected, setSelected] = useState<{ path: string; snapshot: string }>();
  const [body, setBody] = useState('');
  const [reply, setReply] = useState('');
  const [texts, setTexts] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [data, setData] = useState<Page>();
  const snapshot = JSON.stringify([contentId, revision, version, language]);
  const path = selected?.snapshot === snapshot ? selected.path : '';
  const endpoint = '/api/editor-discussions/';
  const url = endpoint + encodeURIComponent(contentId);
  const dates = new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' });
  const reload = () => setRefresh((n) => n + 1);

  useEffect(() => {
    if (!open) return;
    const query = new URLSearchParams({ locale: language, page: String(page) });
    if (revision) query.set('revision', revision);
    const ctrl = new AbortController();
    setData(undefined);
    setError('');
    apiFetch(url + '?' + query, { signal: ctrl.signal, cache: 'no-store' })
      .then(async (response) => {
        if (!response.ok) throw Error(response.status === 403 ? t('access.denied') : l.loadFail);
        const next = await response.json();
        if (!ctrl.signal.aborted) setData(next);
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) setError(e instanceof Error ? e.message : l.loadFail);
      });
    return () => ctrl.abort();
  }, [url, language, revision, version, page, refresh, open, l, t]);

  function choose(path: string) {
    setSelected({ path, snapshot });
    if (details.current) details.current.open = true;
    setOpen(true);
    requestAnimationFrame(() => {
      details.current?.scrollIntoView({ block: 'center' });
      target.current?.focus({ preventScroll: true });
    });
  }

  function go(path: string) {
    // Nested arrays may have been collapsed since this note was created.
    const rows = root.current?.querySelectorAll<HTMLElement>('[data-item-path],[data-field-path]');
    if (!rows) return;
    for (const row of rows) {
      const parent = row.dataset.itemPath;
      if (parent && path.startsWith(parent + '.')) {
        const toggle = row.querySelector<HTMLButtonElement>('button[aria-expanded]');
        if (toggle?.getAttribute('aria-expanded') === 'false' && !toggle.matches(':disabled')) {
          toggle.click();
          requestAnimationFrame(() => go(path));
          return;
        }
      }
      if ((parent || row.dataset.fieldPath) === path) {
        row.scrollIntoView({ block: 'center' });
        row
          .querySelector<HTMLElement>(
            'input,textarea,select,button[aria-expanded],[contenteditable=true]'
          )
          ?.focus({ preventScroll: true });
        return;
      }
    }
  }

  async function send(action: 'add' | 'reply' | 'resolve', thread?: Thread) {
    if (busy) return;
    const payload = thread
      ? {
          lock: thread.lock,
          ...(action === 'reply'
            ? { body: texts[thread.id].trim() }
            : { resolved: !thread.resolved_at }),
        }
      : {
          path,
          body: body.trim(),
          source_version: version,
          revision_id: revision,
          locale: language,
        };
    setBusy(true);
    setError('');
    try {
      const response = await apiFetch(
        thread ? endpoint + encodeURIComponent(thread.id) + '/' + action : url,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        }
      );
      if (!response.ok)
        throw Error(
          response.status === 409
            ? l.conflict
            : response.status === 403
              ? t('access.denied')
              : t('editorial.failed')
        );
      if (!thread) setBody('');
      else if (action === 'reply') {
        setReply('');
        setTexts((old) => ({ ...old, [thread.id]: '' }));
      }
      setPage(1);
      reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : t('editorial.failed'));
    } finally {
      setBusy(false);
    }
  }
  function message(note: Note) {
    return (
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-x-2 text-xs text-muted">
          <strong className="text-foreground">{note.author || l.unknown}</strong>
          <time dateTime={note.created_at}>{dates.format(new Date(note.created_at))}</time>
        </div>
        <p className="whitespace-pre-wrap break-words text-sm" dir="auto">
          {note.body}
        </p>
      </div>
    );
  }
  const stale = data && data.source_version !== version;
  const canWrite = !dirty && !stale && !!data?.targets.length;
  const valid = canWrite && data?.targets.some((item) => item.path === path);
  return (
    <div ref={root} className="contents">
      <ChooseTarget.Provider value={choose}>{children}</ChooseTarget.Provider>
      <details
        ref={details}
        onToggle={(e) => setOpen(e.currentTarget.open)}
        className="min-w-0 rounded-xl border border-border bg-surface-muted/50 p-3"
      >
        <summary className="cursor-pointer text-sm font-semibold">
          <MessageSquareText size={16} aria-hidden className="me-2 inline text-primary" />
          {l.discussion}
          {language ? ' · ' + language.toUpperCase() : ''}
        </summary>
        <div className="mt-3 min-w-0 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <p className="text-sm text-muted">{l.internal}</p>
            <button
              type="button"
              aria-label={t('dashboard.refresh')}
              className={btnSmSecondary}
              disabled={busy}
              onClick={reload}
            >
              <RefreshCw size={15} />
            </button>
          </div>
          {error && (
            <p className={alertError} role="alert">
              {error}
            </p>
          )}
          {!data && !error && <p role="status">{t('common.loading')}</p>}
          {data && (
            <>
              {!canWrite && (
                <p className="text-sm text-muted" role="status">
                  {stale ? l.conflict : l.saveFirst}
                </p>
              )}
              <label className={labelClass}>
                {l.target}
                <select
                  ref={target}
                  data-testid="discussion-target"
                  className={inputClass + ' max-w-full'}
                  value={valid ? path : ''}
                  disabled={busy || !canWrite}
                  onChange={(e) => setSelected({ path: e.target.value, snapshot })}
                >
                  <option value="" disabled>
                    {l.target}
                  </option>
                  {data.targets.map((item) => (
                    <option key={item.path} value={item.path}>
                      {item.label} · {item.path}
                    </option>
                  ))}
                </select>
              </label>
              <label className={labelClass}>
                {l.message}
                <textarea
                  className={inputClass}
                  data-testid="discussion-body"
                  value={body}
                  disabled={busy}
                  maxLength={2000}
                  rows={2}
                  onChange={(e) => setBody(e.target.value)}
                />
              </label>
              <button
                type="button"
                data-testid="discussion-add"
                className={btnPrimary}
                onClick={() => send('add')}
                disabled={busy || !valid || !body.trim()}
              >
                {t('common.add')}
              </button>
              {!data.items.length && <p className="text-sm text-muted">{l.empty}</p>}
              {data.items.map((thread) => {
                const closed = !!thread.resolved_at;
                const same =
                  thread.revision_id === (revision ?? null) && thread.source_version === version;
                // Older servers only provide the original address. Never reuse it for another snapshot.
                const current =
                  thread.current_path === undefined
                    ? same
                      ? thread.path
                      : null
                    : thread.current_path;
                const active = canWrite && data.targets.find((item) => item.path === current);
                return (
                  <article
                    key={thread.id}
                    data-testid={'discussion-' + thread.id}
                    className="space-y-3 break-words rounded-xl border border-border bg-surface p-3"
                  >
                    <header className="flex flex-wrap items-center gap-2 text-xs text-muted">
                      <code dir="ltr" className="break-all font-semibold text-primary">
                        {thread.path}
                        {active && active.path !== thread.path && ' → ' + active.path}
                      </code>
                      {thread.block_type && <span>{thread.block_type}</span>}
                      <span>
                        {thread.revision_number
                          ? '#' + thread.revision_number
                          : 'v' + thread.source_version}
                      </span>
                      {!same && <span>{l.older}</span>}
                      {active && (
                        <button
                          type="button"
                          className="text-primary underline"
                          data-testid={'discussion-go-' + active.path}
                          onClick={() => go(active.path)}
                        >
                          {l.go} · <bdi>{active.label}</bdi>
                        </button>
                      )}
                      {closed && (
                        <span className="ms-auto inline-flex items-center gap-1 text-success">
                          <CheckCheck size={14} />
                          {l.resolved} · {thread.resolved_by || l.unknown}
                        </span>
                      )}
                    </header>
                    {message(thread)}
                    {thread.replies.map((note, i) => (
                      <div key={i} className="ms-2 border-s-2 border-border ps-3">
                        {message(note)}
                      </div>
                    ))}
                    {!closed && reply === thread.id && (
                      <label className={labelClass}>
                        {l.reply}
                        <textarea
                          className={inputClass}
                          data-testid="discussion-answer"
                          maxLength={2000}
                          rows={2}
                          disabled={busy}
                          value={texts[thread.id] || ''}
                          onChange={(e) => setTexts({ ...texts, [thread.id]: e.target.value })}
                        />
                      </label>
                    )}
                    <div className="flex flex-wrap gap-2">
                      {!closed &&
                        (reply === thread.id ? (
                          <>
                            <button
                              type="button"
                              data-testid="discussion-send"
                              disabled={busy || !texts[thread.id]?.trim()}
                              className={btnPrimary}
                              onClick={() => send('reply', thread)}
                            >
                              {l.reply}
                            </button>
                            <button
                              type="button"
                              disabled={busy}
                              className={btnSmSecondary}
                              onClick={() => setReply('')}
                            >
                              {t('common.cancel')}
                            </button>
                          </>
                        ) : (
                          <button
                            type="button"
                            data-testid="discussion-reply"
                            disabled={busy}
                            className={btnSmSecondary}
                            onClick={() => setReply(thread.id)}
                          >
                            {l.reply}
                          </button>
                        ))}
                      {thread.can_resolve && (
                        <button
                          type="button"
                          data-testid="discussion-resolve"
                          disabled={busy}
                          className={btnSmSecondary}
                          onClick={() => send('resolve', thread)}
                        >
                          {closed ? l.reopen : l.resolve}
                        </button>
                      )}
                    </div>
                  </article>
                );
              })}
              {(page > 1 || data.more) && (
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    className={btnSmSecondary}
                    disabled={busy || page === 1}
                    onClick={() => setPage(page - 1)}
                  >
                    {t('common.previous')}
                  </button>
                  <button
                    type="button"
                    className={btnSmSecondary}
                    disabled={busy || !data.more}
                    onClick={() => setPage(page + 1)}
                  >
                    {t('common.next')}
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </details>
    </div>
  );
}
