'use client';

import { useEffect, useState, type FormEvent } from 'react';
import type { Dictionary } from '@/lib/i18n/dictionaries/en';

type Comment = { id: string; author: string; body: string; created_at: string };
type Thread = { enabled: boolean; items: Comment[]; total: number };

export function Comments({
  slug,
  labels,
  locale,
}: {
  slug: string;
  labels: Dictionary['comments'];
  locale: string;
}) {
  const path = '/api/comments/post/' + encodeURIComponent(slug);
  const [thread, setThread] = useState<Thread | null>(null);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle');
  const [author, setAuthor] = useState('');
  const [body, setBody] = useState('');

  // Discussion changes independently of the article's static ISR snapshot.
  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      setLoading(true);
      try {
        const res = await fetch(path + '?offset=' + offset, {
          signal: controller.signal,
          cache: 'no-store',
        });
        if (!res.ok) return;
        const next: Thread = await res.json();
        if (!controller.signal.aborted) {
          setThread((previous) => {
            if (!previous || !offset || !next.enabled) return next;
            const seen = new Set(previous.items.map((item) => item.id));
            return {
              ...next,
              items: [...previous.items, ...next.items.filter((item) => !seen.has(item.id))],
            };
          });
        }
      } catch {
        // The article remains usable if comments are unavailable.
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };
    void load();
    return () => controller.abort();
  }, [path, offset]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (state === 'sending' || !author.trim() || !body.trim()) return;
    setState('sending');
    try {
      const response = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ author, body }),
      });
      if (!response.ok) throw new Error();
      setState('sent');
      setBody('');
    } catch {
      setState('error');
    }
  }

  if (!thread?.enabled) return null;
  const input =
    'mt-2 block rounded-xl bg-surface px-4 py-3 border border-border-strong text-base font-normal w-full focus-visible:ring-2 focus-visible:ring-ring';
  return (
    <section aria-labelledby="comments-heading" className="mt-12 border-t border-border pt-8">
      <h2 id="comments-heading" className="section-title">
        {labels.title} ({thread.total})
      </h2>
      <form
        onSubmit={submit}
        data-comment-draft={state !== 'sent' && (author || body) ? 'true' : undefined}
        className="mt-6 space-y-5 rounded-2xl bg-surface-muted p-5 text-sm sm:p-8"
      >
        <label className="block font-medium sm:max-w-xs">
          {labels.name}
          <input
            autoComplete="name"
            disabled={state === 'sending'}
            className={input}
            required
            maxLength={80}
            value={author}
            onChange={(e) => setAuthor(e.target.value)}
          />
        </label>
        <label className="block font-medium">
          {labels.body}
          <textarea
            disabled={state === 'sending'}
            className={input}
            rows={4}
            required
            maxLength={3000}
            value={body}
            onChange={(e) => {
              setBody(e.target.value);
              setState('idle');
            }}
          />
        </label>
        <p className="text-muted text-sm" role="status">
          {state === 'sent' ? labels.sent : labels.review}
        </p>
        {state === 'error' && <p role="alert">{labels.error}</p>}
        <button
          type="submit"
          disabled={state === 'sending' || !author.trim() || !body.trim()}
          className="button disabled:cursor-not-allowed disabled:opacity-65"
        >
          {labels.submit}
        </button>
      </form>
      <ul className="mt-8 divide-y divide-border">
        {thread.items.map((item) => (
          <li key={item.id} className="py-5 break-words">
            <span dir="auto" className="font-semibold">
              {item.author}
            </span>
            <time className="mx-3 text-muted text-sm" dateTime={item.created_at}>
              {new Date(item.created_at).toLocaleDateString(locale)}
            </time>
            <p dir="auto" className="mt-2 whitespace-pre-wrap">
              {item.body}
            </p>
          </li>
        ))}
      </ul>
      {thread.items.length < thread.total && (
        <button
          type="button"
          className="text-primary font-medium"
          disabled={loading}
          onClick={() => setOffset(thread.items.length)}
        >
          {labels.more}
        </button>
      )}
    </section>
  );
}
