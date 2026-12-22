'use client';

import { useEffect, useState } from 'react';
import { Check, RefreshCw, Trash2, X } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useT } from '@/lib/i18n';
import {
  alertError,
  btnSmDanger,
  btnSmSecondary,
  btnSmSuccess,
  cardClass,
  pageTitleClass,
} from '@/components/ui';

const states = ['pending', 'approved', 'rejected'] as const;
type Status = (typeof states)[number];
type Comment = {
  id: string;
  author: string;
  body: string;
  status: Status;
  created_at: string;
  content_type_id: string;
  slug: string;
};

const pageSize = 20;

export default function CommentsPage() {
  const t = useT();
  const [status, setStatus] = useState<Status>('pending');
  const [page, setPage] = useState(0);
  const [items, setItems] = useState<Comment[]>([]);
  const [total, setTotal] = useState(0);
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setBusy(true);
    setError(false);
    setItems([]);
    async function load() {
      try {
        const params = new URLSearchParams({
          status,
          limit: String(pageSize),
          offset: String(page * pageSize),
        });
        const res = await apiFetch('/api/comments?' + params);
        if (!res.ok) throw new Error();
        const data = await res.json();
        if (cancelled) return;
        if (!data.items.length && page > 0) setPage(page - 1);
        setItems(data.items);
        setTotal(data.total);
      } catch {
        if (!cancelled) setError(true);
      } finally {
        if (!cancelled) setBusy(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [status, page, reload]);

  async function decide(item: Comment, next: 'approved' | 'rejected' | 'delete') {
    if (busy || (next === 'delete' && !confirm(t('moderation.confirm')))) return;
    setBusy(true);
    setError(false);
    const path = '/api/comments/' + encodeURIComponent(item.id);
    try {
      const response =
        next === 'delete'
          ? await apiFetch(path + '?expected_status=' + item.status, { method: 'DELETE' })
          : await apiFetch(path, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ expected_status: item.status, status: next }),
            });
      if (!response.ok) throw new Error();
      setReload((n) => n + 1);
    } catch {
      setError(true);
      setBusy(false);
    }
  }

  return (
    <section className="space-y-6" aria-busy={busy}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className={pageTitleClass}>{t('nav.comments')}</h1>
        <button disabled={busy} className={btnSmSecondary} onClick={() => setReload((n) => n + 1)}>
          <RefreshCw className="h-4 w-4" /> {t('moderation.reload')}
        </button>
      </div>
      <div className="flex flex-wrap gap-2">
        {states.map((state) => (
          <button
            key={state}
            disabled={busy}
            aria-pressed={state === status}
            className={btnSmSecondary + ' aria-pressed:bg-primary/10 aria-pressed:text-primary'}
            onClick={() => {
              setStatus(state);
              setPage(0);
            }}
          >
            {t(`moderation.${state}`)}
            {state === status && !busy && !error && ' (' + total + ')'}
          </button>
        ))}
      </div>
      {error && (
        <p className={alertError} role="alert">
          {t('moderation.changed')}
        </p>
      )}
      {!busy && !error && !items.length && <p className="text-muted">{t('moderation.empty')}</p>}
      {items.map((item) => (
        <article className={cardClass + ' space-y-4 p-5 break-words'} key={item.id}>
          <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <strong dir="auto">{item.author}</strong>
            <span className="text-sm text-muted">
              {item.content_type_id} / {item.slug}
            </span>
            <time className="text-sm text-muted" dateTime={item.created_at}>
              {new Date(item.created_at).toLocaleString()}
            </time>
          </header>
          <p className="whitespace-pre-wrap" dir="auto">
            {item.body}
          </p>
          <div className="flex flex-wrap gap-3">
            {item.status !== 'approved' && (
              <button
                disabled={busy}
                className={btnSmSuccess}
                onClick={() => decide(item, 'approved')}
              >
                <Check className="h-4 w-4" />
                {t('moderation.approve')}
              </button>
            )}
            {item.status !== 'rejected' && (
              <button
                disabled={busy}
                className={btnSmSecondary}
                onClick={() => decide(item, 'rejected')}
              >
                <X className="h-4 w-4" />
                {t('moderation.reject')}
              </button>
            )}
            <button disabled={busy} className={btnSmDanger} onClick={() => decide(item, 'delete')}>
              <Trash2 className="h-4 w-4" />
              {t('moderation.remove')}
            </button>
          </div>
        </article>
      ))}
      {total > pageSize && (
        <div className="flex items-center gap-3">
          <button
            className={btnSmSecondary}
            disabled={busy || !page}
            onClick={() => setPage(page - 1)}
          >
            {t('moderation.previous')}
          </button>
          {page + 1} / {Math.ceil(total / pageSize)}
          <button
            className={btnSmSecondary}
            disabled={busy || (page + 1) * pageSize >= total}
            onClick={() => setPage(page + 1)}
          >
            {t('moderation.next')}
          </button>
        </div>
      )}
    </section>
  );
}
