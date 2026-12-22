'use client';

import { useEffect, useState } from 'react';
import { ArrowRight, Check, Copy, FileText, GitCompare, RefreshCw, Trash2 } from 'lucide-react';
import ContentFields, { ContentReadOnly } from '@/components/ContentFields';
import { request, useTools } from '@/components/transfer/client';
import { PreviewToggle } from '@/components/transfer/PreviewToggle';
import {
  alertError,
  alertSuccess,
  alertWarning,
  badgeMuted,
  badgePrimary,
  badgeSuccess,
  badgeWarning,
  btnPrimary,
  btnSecondary,
  btnSmDanger,
  btnSmSecondary,
  cardClass,
  cardTitleClass,
  checkboxClass,
  inputClass,
  inputSmClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';
import { AccessContext, useAccess } from '@/lib/access';
import { useContentType } from '@/lib/contentTypes';
import type { FieldValues } from '@/lib/fieldValues';

type Box = { id: string; name: string; created_at: string; created_by: string };
type Row = {
  id: string;
  kind: string;
  slug: string;
  title: string;
  version: number;
  status: string;
  state: 'clean' | 'changed' | 'approved' | 'applied';
  conflict: boolean;
  lock: number;
};
type Detail = Pick<Row, 'id' | 'state' | 'lock'> & {
  fields: FieldValues;
  changes: { path: (string | number)[]; old?: unknown; new?: unknown }[];
};

function Status({ state }: { state: Row['state'] }) {
  const { l, t } = useTools();
  const style = {
    clean: badgeMuted,
    changed: badgeWarning,
    approved: badgePrimary,
    applied: badgeSuccess,
  };
  return (
    <span className={style[state]}>
      {state === 'approved' ? t('editorial.approved') : l[state]}
    </span>
  );
}

function Changes({ changes }: { changes: Detail['changes'] }) {
  const { l, t } = useTools();
  const value = (v: unknown) =>
    v === undefined ? '—' : typeof v === 'string' ? v : JSON.stringify(v, null, 2);
  return (
    <section className="space-y-3" data-testid="sandbox-diff">
      <h3 className="font-semibold text-sm flex items-center gap-2">
        <GitCompare size={17} />
        {l.diff} · {changes.length}
      </h3>
      {changes.map((change, i) => (
        <div key={i} className="space-y-1">
          <p dir="ltr" className="font-mono text-xs text-muted [overflow-wrap:anywhere]">
            {change.path.join('.')}
          </p>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-2">
            <div className="rounded-xl p-3 bg-surface-muted min-w-0">
              <p className="text-xs text-muted mb-1">{t('editorial.source')}</p>
              <pre className="whitespace-pre-wrap [overflow-wrap:anywhere] text-sm max-h-60 overflow-auto">
                {value(change.old)}
              </pre>
            </div>
            <div className="rounded-xl p-3 bg-primary/10 min-w-0">
              <p className="text-xs text-primary mb-1">{t('nav.sandbox')}</p>
              <pre className="whitespace-pre-wrap [overflow-wrap:anywhere] text-sm max-h-60 overflow-auto">
                {value(change.new)}
              </pre>
            </div>
          </div>
        </div>
      ))}
    </section>
  );
}

function Form({
  row,
  values,
  change,
  disabled,
}: {
  row: Row;
  values: FieldValues;
  change: (fields: FieldValues) => void;
  disabled: boolean;
}) {
  const access = useAccess();
  const { t } = useTools();
  const { schema, error } = useContentType(row.kind);
  if (error)
    return (
      <p role="alert" className={alertError}>
        {error}
      </p>
    );
  if (!schema) return <p role="status">{t('common.loading')}</p>;
  // Existing files can be selected. Uploads and the shared section library would
  // change the live site, so neither is enabled inside the copy.
  return (
    <AccessContext.Provider value={{ ...access, canUpload: false }}>
      <ContentReadOnly.Provider value={disabled}>
        <fieldset disabled={disabled} className="space-y-4 min-w-0">
          <ContentFields
            fields={schema.fields}
            values={values}
            onChange={(key, value) => change({ ...values, [key]: value })}
          />
        </fieldset>
      </ContentReadOnly.Provider>
    </AccessContext.Provider>
  );
}

export default function SandboxPage() {
  const { l, t, errorMessage } = useTools();
  const { can, account } = useAccess();
  const publisher = can('content:publish');
  const [boxes, setBoxes] = useState<Box[]>([]);
  const [box, setBox] = useState<Box>();
  const [rows, setRows] = useState<Row[]>([]);
  const [detail, setDetail] = useState<Detail>();
  const [edits, setEdits] = useState<FieldValues>();
  const [formGeneration, setFormGeneration] = useState(0);
  const dirty = !!edits;
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [name, setName] = useState('');
  const [filter, setFilter] = useState('');
  const [copyAll, setCopyAll] = useState(false);
  const [count, setCount] = useState<number | null>();
  const [refresh, setRefresh] = useState(0);
  const q = copyAll ? undefined : filter.trim();
  const [search, setSearch] = useState('');
  const [busy, setBusy] = useState(true);
  const canCreate = !busy && q !== '' && !!name.trim() && !!count && count <= 1000;
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const active = rows.find((row) => row.id === detail?.id);
  const base = 'sandbox/' + box?.id;
  const selection = rows.filter(
    (row) => row.state === 'approved' && !row.conflict && picked.has(row.id)
  );
  const visible = rows.filter((row) =>
    (row.title + ' ' + row.slug + ' ' + row.kind)
      .toLowerCase()
      .includes(search.toLowerCase().trim())
  );

  useEffect(() => {
    if (q === '') return;
    let ignore = false;
    const timer = setTimeout(async () => {
      try {
        const params = q === undefined ? '' : '?' + new URLSearchParams({ q });
        const result = await request<{ count: number }>('sandbox/count' + params);
        if (!ignore) setCount(result.count);
      } catch {
        if (!ignore) setCount(null);
      }
    }, 300);
    return () => {
      ignore = true;
      clearTimeout(timer);
    };
  }, [q, refresh]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    // Next Link changes routes without unloading the document.
    const guardLink = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey)
        return;
      const link = e.target instanceof Element ? e.target.closest('a[href]') : null;
      if (
        !(link instanceof HTMLAnchorElement) ||
        (link.target && link.target !== '_self') ||
        link.hasAttribute('download') ||
        link.origin !== window.location.origin ||
        link.pathname === window.location.pathname
      )
        return;
      if (!window.confirm(l.discard)) {
        e.preventDefault();
        e.stopPropagation();
      }
    };
    window.addEventListener('beforeunload', warn);
    document.addEventListener('click', guardLink, true);
    return () => {
      window.removeEventListener('beforeunload', warn);
      document.removeEventListener('click', guardLink, true);
    };
  }, [dirty, l.discard]);

  useEffect(() => {
    let ignore = false;
    async function load() {
      try {
        const result = await request<{ items: Box[] }>('sandbox');
        if (ignore) return;
        setBoxes(result.items);
        if (result.items.length) {
          const first = result.items[0];
          const entries = await request<{ items: Row[] }>('sandbox/' + first.id);
          if (!ignore) {
            setBox(first);
            setRows(entries.items);
          }
        }
      } catch {
        if (!ignore) setError(t('content.loadError'));
      } finally {
        if (!ignore) setBusy(false);
      }
    }
    void load();
    return () => {
      ignore = true;
    };
  }, []);

  function leave() {
    return !edits || window.confirm(l.discard);
  }
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await fn();
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }
  async function open(next?: Box) {
    const entries = next ? await request<{ items: Row[] }>('sandbox/' + next.id) : { items: [] };
    setBox(next);
    setRows(entries.items);
    setDetail(undefined);
    setEdits(undefined);
    setPicked(new Set());
    setSearch('');
  }
  function create() {
    if (!canCreate || !leave()) return;
    void run(async () => {
      const copy = await request<Box>('sandbox', 'POST', {
        name: name.trim(),
        q,
        expected_count: count,
      }).catch((err) => {
        setCount(undefined);
        setRefresh((n) => n + 1);
        throw err;
      });
      setName('');
      setFilter('');
      setCopyAll(false);
      setCount(undefined);
      setBoxes([copy, ...boxes]);
      await open(copy);
    });
  }
  function remove() {
    if (!box || !window.confirm(l.removeBox)) return;
    void run(async () => {
      await request(base, 'DELETE');
      const kept = boxes.filter((item) => item.id !== box.id);
      setBoxes(kept);
      await open(undefined);
      if (kept.length) await open(kept[0]);
    });
  }
  function loadForm(item: Detail) {
    setDetail(item);
    setEdits(undefined);
    // Discard local block keys and undo history even when reloading the same revision.
    setFormGeneration((n) => n + 1);
  }
  function update(item: Detail) {
    setRows((old) =>
      old.map((row) =>
        row.id === item.id
          ? {
              ...row,
              lock: item.lock,
              state: item.state,
              title: String(item.fields.title || row.slug),
            }
          : row
      )
    );
    loadForm(item);
    setPicked((old) => {
      const next = new Set(old);
      next.delete(item.id);
      return next;
    });
  }
  function select(row: Row) {
    if (!leave()) return;
    void run(async () => {
      const item = await request<Detail>(base + '/entries/' + row.id);
      if (item.lock !== row.lock) throw new Error('copy_conflict');
      loadForm(item);
    });
  }
  function save() {
    if (!edits || !detail) return;
    void run(async () => {
      update(
        await request<Detail>(base + '/entries/' + detail.id, 'PUT', {
          fields: edits,
          lock: detail.lock,
        })
      );
      setNotice(t('editorial.saved'));
    });
  }
  function approve() {
    if (edits || !detail) return;
    void run(async () => {
      update(
        await request<Detail>(base + '/entries/' + detail.id + '/approve', 'POST', {
          lock: detail.lock,
        })
      );
      setNotice(t('editorial.approved'));
    });
  }
  function apply() {
    if (edits || !selection.length) return;
    const preview = selection.map((row) => row.kind + '/' + row.slug);
    if (!window.confirm([l.confirm, ...preview].join('\n'))) return;
    void run(async () => {
      const entries = selection.map(({ id, lock }) => ({ id, lock }));
      const result = await request<{ applied: number }>(base + '/apply', 'POST', { entries });
      await open(box);
      setNotice(l.applied + ' · ' + result.applied);
    });
  }
  return (
    <div className="space-y-5">
      <header>
        <h1 className={pageTitleClass}>{t('nav.sandbox')}</h1>
        <p className={pageDescriptionClass}>{l.boxIntro}</p>
      </header>
      <form
        className={cardClass + ' p-4 sm:p-5'}
        onSubmit={(e) => {
          e.preventDefault();
          create();
        }}
      >
        <label className={labelClass} htmlFor="sandbox-name">
          {l.newBox}
        </label>
        <div className="flex flex-wrap gap-3 items-center">
          <input
            id="sandbox-name"
            maxLength={100}
            className={inputClass + ' flex-1 min-w-[12rem]'}
            value={name}
            onChange={(e) => setName(e.target.value)}
            data-testid="sandbox-name"
            disabled={busy}
          />
          <input
            type="search"
            maxLength={200}
            className={inputClass + ' flex-1 min-w-[12rem]'}
            aria-label={l.filter}
            placeholder={l.filter}
            value={copyAll ? '' : filter}
            onChange={(e) => {
              if (e.target.value.trim() !== q) setCount(undefined);
              setFilter(e.target.value);
            }}
            data-testid="sandbox-filter"
            disabled={busy || copyAll}
          />
          <button
            type="submit"
            className={btnPrimary}
            data-testid="sandbox-create"
            disabled={!canCreate}
          >
            <Copy size={16} />
            {l.createBox}
          </button>
        </div>
        <div className="mt-3 flex gap-4 items-center flex-wrap text-sm">
          <label className="flex gap-2 items-center">
            <input
              type="checkbox"
              className={checkboxClass}
              checked={copyAll}
              disabled={busy}
              data-testid="sandbox-all"
              onChange={(e) => {
                setCount(undefined);
                setCopyAll(e.target.checked);
              }}
            />
            {l.copyAll}
          </label>
          {q !== '' && (
            <span
              role="status"
              data-testid="sandbox-count"
              className={count === 0 || (count && count > 1000) ? badgeWarning : badgeMuted}
            >
              {count === null
                ? t('content.loadError')
                : count === undefined
                  ? t('common.loading')
                  : t('nav.content') + ' · ' + count}
            </span>
          )}
          {count === null && (
            <button
              type="button"
              className={btnSmSecondary}
              onClick={() => {
                setCount(undefined);
                setRefresh((n) => n + 1);
              }}
            >
              {t('moderation.reload')}
            </button>
          )}
        </div>
        <p className="text-xs text-muted mt-2">{l.limits}</p>
      </form>
      {boxes.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <select
            className={inputSmClass + ' min-w-0 max-w-xs'}
            value={box?.id || ''}
            disabled={busy}
            aria-label={t('nav.sandbox')}
            data-testid="sandbox-switch"
            onChange={(e) => {
              const next = boxes.find((b) => b.id === e.target.value);
              if (leave()) void run(() => open(next));
            }}
          >
            {!box && <option value="">—</option>}
            {boxes.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name} · {new Date(b.created_at).toLocaleDateString()}
              </option>
            ))}
          </select>
          <button
            type="button"
            className={btnSmSecondary}
            disabled={busy}
            onClick={() => {
              if (leave())
                void run(async () => {
                  const list = await request<{ items: Box[] }>('sandbox');
                  setBoxes(list.items);
                  await open(list.items.find((b) => b.id === box?.id) || list.items[0]);
                });
            }}
          >
            <RefreshCw size={14} />
            {t('moderation.reload')}
          </button>
          {box && (publisher || box.created_by === account.id) && (
            <button
              type="button"
              className={btnSmDanger}
              disabled={busy}
              onClick={remove}
              data-testid="sandbox-delete"
            >
              <Trash2 size={14} />
              {t('common.delete')}
            </button>
          )}
          {box && publisher && (
            <button
              className={btnPrimary + ' ms-auto'}
              disabled={busy || !!edits || !selection.length || selection.length > 100}
              data-testid="sandbox-apply"
              type="button"
              onClick={apply}
            >
              {l.apply} · {selection.length}/100
              <ArrowRight size={16} className="rtl:rotate-180" />
            </button>
          )}
        </div>
      )}
      {busy && (
        <p role="status" className="text-muted text-sm">
          {t('common.loading')}
        </p>
      )}
      {error && (
        <p role="alert" className={alertError + ' sticky top-20 z-10 bg-surface'}>
          {error}
        </p>
      )}
      {notice && (
        <p role="status" data-testid="sandbox-notice" className={alertSuccess}>
          {notice}
        </p>
      )}
      {box && !rows.length && <p className={cardClass + ' p-5 text-muted'}>{t('content.empty')}</p>}
      {box && rows.length > 0 && (
        <div className="grid gap-5 items-start lg:grid-cols-[minmax(0,19rem)_minmax(0,1fr)]">
          <section className={cardClass + ' min-w-0 p-3'}>
            <div className="flex justify-between gap-2 items-center mb-3">
              <h2 className={cardTitleClass}>{t('nav.content')}</h2>
              <span className={badgeMuted}>
                {visible.length}/{rows.length}
              </span>
            </div>
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              disabled={busy}
              className={inputSmClass}
              aria-label={t('dashboard.search')}
              placeholder={t('dashboard.search')}
            />
            <div className="mt-3 space-y-1 max-h-[40vh] lg:max-h-[65vh] overflow-auto">
              {visible.map((row) => (
                <div
                  key={row.id}
                  className={
                    'rounded-lg flex items-center gap-2 px-2 py-1 ' +
                    (active?.id === row.id ? 'bg-primary/10' : 'hover:bg-surface-muted')
                  }
                >
                  {publisher && row.state === 'approved' && !row.conflict && (
                    <input
                      type="checkbox"
                      className={checkboxClass + ' shrink-0'}
                      aria-label={row.title}
                      disabled={busy || (!picked.has(row.id) && selection.length >= 100)}
                      data-testid={'sandbox-pick-' + row.kind + '-' + row.slug}
                      checked={picked.has(row.id)}
                      onChange={(e) => {
                        const next = new Set(picked);
                        if (e.target.checked) next.add(row.id);
                        else next.delete(row.id);
                        setPicked(next);
                      }}
                    />
                  )}
                  <button
                    type="button"
                    className="flex-1 text-start min-w-0 py-2"
                    disabled={busy}
                    onClick={() => select(row)}
                    data-testid={'sandbox-row-' + row.kind + '-' + row.slug}
                    aria-pressed={row.id === active?.id}
                  >
                    <span className="block truncate text-sm font-semibold">{row.title}</span>
                    <bdi dir="ltr" className="block truncate text-xs text-muted">
                      {row.kind}/{row.slug}
                    </bdi>
                    <span className="mt-1.5 flex flex-wrap items-center gap-1.5">
                      <Status state={row.state} />
                      {row.conflict && <span className={badgeWarning}>{t('editorial.stale')}</span>}
                    </span>
                  </button>
                </div>
              ))}
            </div>
          </section>
          {active && detail ? (
            <section
              data-testid="sandbox-entry"
              className={cardClass + ' p-4 sm:p-6 min-w-0 space-y-5'}
            >
              <header className="flex flex-wrap justify-between gap-2">
                <div className="min-w-0">
                  <h2 className={cardTitleClass + ' [overflow-wrap:anywhere]'}>{active.title}</h2>
                  <bdi className="block text-xs text-muted [overflow-wrap:anywhere]" dir="ltr">
                    {active.kind}/{active.slug} · v{active.version}
                  </bdi>
                </div>
                <div className="flex gap-2 items-center flex-wrap">
                  <span className={badgeMuted}>
                    {active.status === 'published' ? t('common.published') : t('common.draft')}
                  </span>
                  {edits ? (
                    <span className={badgeWarning}>{t('editorial.pending')}</span>
                  ) : (
                    <Status state={detail.state} />
                  )}
                </div>
              </header>
              {active.conflict && <p className={alertWarning}>{l.conflict}</p>}
              {(active.kind === 'page' || active.kind === 'post') && (
                <PreviewToggle
                  key={'preview-' + active.id}
                  fields={edits || detail.fields}
                  page={active.kind === 'page'}
                />
              )}
              {detail.changes.length > 0 && !edits && <Changes changes={detail.changes} />}
              {detail.state !== 'applied' && !active.conflict && (
                <div className="flex gap-3 flex-wrap items-center">
                  <button
                    type="button"
                    className={btnSecondary}
                    data-testid="sandbox-save"
                    disabled={busy || !edits}
                    onClick={save}
                  >
                    {t('common.save')}
                  </button>
                  {publisher && detail.state === 'changed' && (
                    <button
                      type="button"
                      className={btnPrimary}
                      data-testid="sandbox-approve"
                      disabled={busy || !!edits}
                      onClick={approve}
                    >
                      <Check size={16} />
                      {t('editorial.approve')}
                    </button>
                  )}
                  {edits && (
                    <button
                      type="button"
                      data-testid="sandbox-cancel"
                      className={btnSmSecondary}
                      disabled={busy}
                      onClick={() => select(active)}
                    >
                      {t('common.cancel')}
                    </button>
                  )}
                </div>
              )}
              <Form
                key={formGeneration}
                row={active}
                values={edits || detail.fields}
                change={setEdits}
                disabled={busy || detail.state === 'applied' || active.conflict}
              />
            </section>
          ) : (
            <section
              className={
                cardClass + ' hidden lg:flex justify-center items-center gap-2 p-10 text-muted'
              }
            >
              <FileText size={19} />
              {t('content.preview')}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
