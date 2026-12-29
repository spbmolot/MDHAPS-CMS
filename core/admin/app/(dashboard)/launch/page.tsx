'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { ArrowUpRight, Check, Download, RefreshCw, ShieldCheck } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useI18n, isRtl } from '@/lib/i18n';
import { btnPrimary, btnSecondary, cardClass, inputSmClass } from '@/components/ui';
import { labels, type Labels } from './labels';

const links = {
  import: '/transfer',
  redirects: '/transfer',
  published: '/content',
  translations: '/translations',
  forms: '/forms',
  delivery: '/forms',
  editorial: '/content',
  approval: '/settings',
  extensions: '/appearance',
  advisories: '/plugins',
  runtime: '/appearance',
  queue: '/settings',
  access: '/users',
  restore: 'python core/api/scripts/backup.py restore --help',
  capacity: 'python tests/load/scale_run.py --help',
} as const;
type Code = keyof typeof links;
type State = 'ok' | 'na' | 'accepted' | 'verified' | 'manual' | 'blocker' | 'warning';
type Item = { code: Code; state: State; count: number; snapshot: string; decided_at?: string };
type Review = {
  version: string;
  checked_at: string;
  can_decide: boolean;
  ready: boolean;
  items: Item[];
};
const action = {
  warning: 'accepted',
  manual: 'verified',
  accepted: 'revoked',
  verified: 'revoked',
} as const;
const groups = ['blocker', 'warning', 'manual', 'accepted'] as const;
const badge: Record<State, string> = {
  ok: 'text-emerald-700 dark:text-emerald-300',
  verified: 'text-emerald-700 dark:text-emerald-300',
  na: 'text-muted',
  accepted: 'text-primary',
  manual: 'text-sky-700 dark:text-sky-300',
  blocker: 'text-red-700 dark:text-red-300',
  warning: 'text-amber-700 dark:text-amber-300',
};

function nextStep(row: Item, l: Labels) {
  if (row.state !== 'manual' && row.state !== 'blocker') return undefined;
  if (row.code === 'forms') return l.formHelp;
  if (row.code === 'redirects') return l.routeHelp;
  if (row.code === 'access') return row.state === 'blocker' ? l.registryError : l.accessHelp;
  return undefined;
}

function download(data: Review, l: Labels, locale: Parameters<typeof isRtl>[0]) {
  // Build a new document with an explicit allowlist. Never copy the operator's DOM.
  const doc = document.implementation.createHTMLDocument(l.title);
  doc.documentElement.lang = locale;
  doc.documentElement.dir = isRtl(locale) ? 'rtl' : 'ltr';
  const meta = doc.createElement('meta');
  meta.setAttribute('charset', 'utf-8');
  doc.head.prepend(meta);
  const add = (tag: string, value: string, parent: HTMLElement = doc.body) => {
    const el = doc.createElement(tag);
    el.textContent = value;
    parent.appendChild(el);
    return el;
  };
  add(
    'style',
    'body{font:16px/1.55 system-ui,sans-serif;margin:5vw auto;padding:0 1rem;max-width:54rem;color:#173833}table{width:100%;border-collapse:collapse}td,th{text-align:start;padding:.6em;border-bottom:1px solid #c5d7d1}h1{line-height:1.25}p{color:#43645e}',
    doc.head
  );
  add('h1', l.title);
  add('p', 'MDHAPS ' + data.version + ' · ' + new Date(data.checked_at).toLocaleString(locale));
  add('h2', data.ready ? l.ready : l.pending);
  const table = add('table', '');
  const head = add('tr', '', table);
  for (const name of [l.all, l.summary, l.count]) add('th', name, head);
  for (const row of data.items) {
    const tr = add('tr', '', table);
    for (const value of [
      l[row.code],
      l[row.state],
      row.count || row.code === 'published' ? String(row.count) : '—',
    ])
      add('td', value, tr);
  }
  add('p', l.evidence);
  const file = new Blob(['<!doctype html>', doc.documentElement.outerHTML], {
    type: 'text/html;charset=utf-8',
  });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(file);
  a.download = 'mdhaps-launch-' + data.checked_at.slice(0, 10) + '.html';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

export default function Launch() {
  const { locale } = useI18n();
  const l = labels[locale];
  const [data, setData] = useState<Review>();
  const [busy, setBusy] = useState(true);
  const [failed, setFailed] = useState(false);
  const [filter, setFilter] = useState<State>();
  const [selected, setSelected] = useState<Code>();
  const [reference, setReference] = useState('');
  const controller = useRef<AbortController | null>(null);
  const reload = useCallback(async (item?: Item, ref?: string) => {
    controller.current?.abort();
    const ctl = new AbortController();
    controller.current = ctl;
    const signal = ctl.signal;
    setBusy(true);
    setFailed(false);
    try {
      let response: Response | undefined;
      if (item && item.state in action) {
        response = await apiFetch('/api/launch/decisions?include_report=true', {
          method: 'POST',
          signal,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            code: item.code,
            snapshot: item.snapshot,
            decision: action[item.state as keyof typeof action],
            reference: ref,
          }),
        });
        if (!response.ok) throw Error();
      }
      if (!response || response.status === 204) {
        response = await apiFetch('/api/launch', { cache: 'no-store', signal });
      }
      if (!response.ok) throw Error();
      const next: Review = await response.json();
      if (!signal.aborted) {
        setData(next);
        setFilter(undefined);
        setSelected(undefined);
        setReference('');
      }
    } catch {
      if (!signal.aborted) {
        setFailed(true);
        setData(undefined);
      }
    } finally {
      if (!signal.aborted) setBusy(false);
    }
  }, []);
  useEffect(() => {
    void reload();
    return () => controller.current?.abort();
  }, [reload]);
  const rows = (data?.items ?? []).filter((r) => !filter || r.state === filter);
  return (
    <div className="space-y-5 max-w-6xl">
      <div className="flex flex-wrap gap-4 items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{l.title}</h1>
          <p className="text-sm text-muted mt-2 max-w-xl">{l.intro}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={btnSecondary}
            disabled={busy}
            onClick={() => void reload()}
          >
            <RefreshCw size={16} className={busy ? 'animate-spin' : ''} />
            {l.refresh}
          </button>
          <button
            type="button"
            className={btnPrimary}
            disabled={busy || !data}
            onClick={() => data && download(data, l, locale)}
          >
            <Download size={16} />
            {l.exportReport}
          </button>
        </div>
      </div>
      {failed && (
        <p role="alert" className="text-red-600">
          {l.error}
        </p>
      )}
      {busy && (
        <p role="status" className="text-muted">
          {l.checking}
        </p>
      )}
      {data && (
        <>
          <div className={cardClass + ' p-5 space-y-4'}>
            <div className="flex gap-3 items-center flex-wrap">
              <ShieldCheck className="text-primary" aria-hidden />
              <h2 className="font-bold text-lg">{data.ready ? l.ready : l.pending}</h2>
              <span className="ms-auto text-xs text-muted">
                MDHAPS {data.version} · {new Date(data.checked_at).toLocaleString(locale)}
              </span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {groups.map((k) => (
                <button
                  key={k}
                  type="button"
                  disabled={busy}
                  aria-pressed={filter === k}
                  onClick={() => {
                    setSelected(undefined);
                    setFilter(filter === k ? undefined : k);
                  }}
                  className={
                    'rounded-xl border p-3 text-start hover:border-primary ' +
                    (filter === k ? 'bg-primary/10 border-primary' : 'border-border')
                  }
                >
                  <span className={'block text-2xl font-bold tabular-nums ' + badge[k]}>
                    {data.items.filter((r) => r.state === k).length}
                  </span>
                  <span className="text-sm">{l[k]}</span>
                </button>
              ))}
            </div>
            <p className="text-sm text-muted">{l.evidence}</p>
          </div>
          <div className={cardClass + ' divide-y divide-border'}>
            <div className="p-4 flex gap-2 items-center justify-between">
              <h2 className="font-semibold">
                {filter ? l[filter] : l.all} · {rows.length}
              </h2>
              {filter && (
                <button
                  className="text-sm text-primary"
                  type="button"
                  onClick={() => setFilter(undefined)}
                >
                  {l.all}
                </button>
              )}
            </div>
            {rows.map((row) => {
              const act =
                row.state in action ? action[row.state as keyof typeof action] : undefined;
              const caption = act ? l[`${act}Action`] : null;
              const hint = nextStep(row, l);
              return (
                <section key={row.code} data-check={row.code} className="px-4 py-3">
                  <div className="flex gap-x-5 gap-y-2 items-center justify-between flex-wrap">
                    <div className="min-w-0 flex-1 basis-60">
                      <h3 className="font-medium text-sm">
                        {l[row.code]}
                        {(row.count > 0 || row.code === 'published') && (
                          <span className="font-bold tabular-nums"> · {row.count}</span>
                        )}
                      </h3>
                      <p className={'text-sm mt-1 ' + badge[row.state]}>
                        {l[row.state]}
                        {row.decided_at &&
                          ' · ' + new Date(row.decided_at).toLocaleDateString(locale)}
                      </p>
                      {hint && <p className="mt-1 text-sm text-muted">{hint}</p>}
                    </div>
                    {act && data.can_decide && (
                      <button
                        type="button"
                        className="text-sm font-medium text-primary disabled:opacity-50"
                        disabled={busy}
                        aria-expanded={selected === row.code}
                        onClick={() => {
                          setSelected(selected === row.code ? undefined : row.code);
                          setReference('');
                        }}
                      >
                        {caption}
                      </button>
                    )}
                    {row.code === 'restore' || row.code === 'capacity' ? (
                      <details className="text-sm text-muted min-w-0 max-w-full">
                        <summary className="cursor-pointer">{l.detail}</summary>
                        <p className="mt-2" dir="ltr">
                          <code>
                            docs/{locale}/{row.code === 'restore' ? 'releases' : 'seo'}.md
                          </code>
                        </p>
                        <code className="block [overflow-wrap:anywhere]" dir="ltr">
                          {links[row.code]}
                        </code>
                      </details>
                    ) : (
                      row.state !== 'na' && (
                        <Link
                          href={
                            row.code === 'access' && row.state === 'blocker'
                              ? '/sites'
                              : links[row.code]
                          }
                          className="text-sm inline-flex gap-1 items-center text-muted hover:text-primary"
                          aria-label={l.detail + ' · ' + l[row.code]}
                        >
                          {l.detail}
                          <ArrowUpRight size={15} />
                        </Link>
                      )
                    )}
                  </div>
                  {selected === row.code && act && data.can_decide && (
                    <form
                      className="my-3 p-4 rounded-xl bg-surface-muted space-y-3"
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (!busy) void reload(row, reference.trim());
                      }}
                    >
                      <p className="text-sm text-muted">{l.note}</p>
                      <label className="block text-sm">
                        {l.reference}
                        <input
                          className={inputSmClass + ' block max-w-sm mt-2'}
                          dir="ltr"
                          required
                          pattern="[A-Za-z0-9][A-Za-z0-9._\-]{2,63}"
                          maxLength={64}
                          placeholder="QA-123"
                          autoComplete="off"
                          value={reference}
                          onChange={(e) => setReference(e.target.value)}
                        />
                      </label>
                      <div className="flex flex-wrap gap-2">
                        <button type="submit" className={btnPrimary} disabled={busy}>
                          <Check size={16} />
                          {l.confirm}
                        </button>
                        <button
                          type="button"
                          className={btnSecondary}
                          disabled={busy}
                          onClick={() => setSelected(undefined)}
                        >
                          {l.cancel}
                        </button>
                      </div>
                    </form>
                  )}
                </section>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
