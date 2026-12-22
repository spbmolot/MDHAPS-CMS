'use client';

import Link from 'next/link';
import { useRef, useState } from 'react';
import { ArrowUpRight, CheckCircle2, FileUp, FileText, Import } from 'lucide-react';

import { request, useTools } from '@/components/transfer/client';
import { PreviewToggle } from '@/components/transfer/PreviewToggle';
import {
  alertError,
  badgeMuted,
  badgeWarning,
  btnPrimary,
  btnSecondary,
  cardClass,
  cardTitleClass,
  checkboxClass,
  inputSmClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

type Item = {
  index: number;
  type?: string;
  fields?: { title: string; body: string; excerpt?: string };
  slug?: string;
  issue?: 'duplicate' | 'skipped' | 'invalid' | 'schema';
  errors?: { field: string }[];
};
type Plan = { format: 'wxr' | 'csv' | 'json'; items: Item[] };
type Row = { id: string; type: string; slug: string };
const formats = { wxr: 'WordPress WXR', csv: 'CSV', json: 'JSON' };
const selectable = (row: Item) => !row.issue || row.issue === 'duplicate';
const validSlug = (value: string) =>
  /^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(value) && value.length <= 255;

export default function ImportPage() {
  const { l, t, errorMessage } = useTools();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [data, setData] = useState('');
  const [name, setName] = useState('');
  const [plan, setPlan] = useState<Plan>();
  const [created, setCreated] = useState<Row[]>([]);
  const [slugs, setSlugs] = useState<string[]>([]);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const ready = plan?.items.filter((row) => selectable(row) && row.issue !== 'duplicate') ?? [];
  const selection =
    plan?.items
      .filter((row) => picked.has(row.index))
      .map(({ index }) => ({ index, slug: slugs[index] })) ?? [];
  const clashes = (row: Item) =>
    (row.issue === 'duplicate' && row.slug === slugs[row.index]) ||
    selection.some(
      (s) =>
        s.index !== row.index &&
        row.type === plan?.items[s.index]?.type &&
        s.slug === slugs[row.index]
    );
  const blocked = selection.some(
    ({ index, slug }) => !validSlug(slug) || (plan && clashes(plan.items[index]))
  );

  async function read(file?: File) {
    if (!file || busy) return;
    setError('');
    setBusy(true);
    setCreated([]);
    setPlan(undefined);
    setName(file.name);
    try {
      if (file.size > 2 * 1024 * 1024) throw new Error('too_large');
      let source = '';
      try {
        source = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer());
      } catch {
        throw new Error('invalid_export');
      }
      const preview = await request<Plan>('transfer/preview', 'POST', { data: source });
      setPlan(preview);
      setData(source);
      setSlugs(preview.items.map((row) => row.slug || ''));
      setPicked(new Set(preview.items.filter((row) => !row.issue).map((row) => row.index)));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  }

  async function apply() {
    if (!plan || !selection.length || blocked || busy) return;
    setError('');
    setBusy(true);
    try {
      const result = await request<{ items: Row[] }>('transfer/apply', 'POST', {
        format: plan.format,
        data,
        selection,
      });
      setCreated(result.items);
      setPlan(undefined);
      setData('');
      setPicked(new Set());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className={pageTitleClass}>{t('nav.transfer')}</h1>
        <p className={pageDescriptionClass}>{l.intro}</p>
      </header>
      <section
        className={cardClass + ' p-4 sm:p-6 flex flex-wrap gap-4 items-center'}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          void read(event.dataTransfer.files[0]);
        }}
      >
        <span className="rounded-xl p-3 text-primary bg-primary/10">
          <FileUp size={24} />
        </span>
        <div className="flex-1 min-w-[12rem] space-y-1">
          <h2 className={cardTitleClass + ' [overflow-wrap:anywhere]'}>
            {name || 'WordPress WXR · CSV · JSON'}
          </h2>
          <p className="text-sm text-muted">{l.fileHint}</p>
          <p className="text-sm text-muted">
            <code dir="ltr" className="[overflow-wrap:anywhere]">
              type,slug,title,body,excerpt
            </code>
          </p>
        </div>
        <input
          className="hidden"
          type="file"
          accept=".xml,.wxr,.json,.csv"
          ref={input}
          aria-label={l.upload}
          disabled={busy}
          data-testid="transfer-file"
          onChange={(event) => void read(event.target.files?.[0])}
        />
        <button
          type="button"
          className={btnSecondary}
          disabled={busy}
          onClick={() => input.current?.click()}
        >
          {l.upload}
        </button>
      </section>
      {busy && (
        <p role="status" className="text-muted">
          {t('common.loading')}
        </p>
      )}
      {error && (
        <p role="alert" className={alertError}>
          {error}
        </p>
      )}
      {plan && (
        <section className={cardClass + ' min-w-0'} data-testid="transfer-plan">
          <div className="flex items-center flex-wrap gap-4 p-4 sm:p-6 border-b border-border">
            <div className="flex-1 space-y-3 min-w-[12rem]">
              <h2 className={cardTitleClass}>
                {l.review} <span className={badgeMuted}>{formats[plan.format]}</span>
              </h2>
              <label className="text-sm flex items-center gap-2">
                <input
                  type="checkbox"
                  className={checkboxClass}
                  disabled={busy || !ready.length}
                  checked={ready.length > 0 && ready.every((row) => picked.has(row.index))}
                  onChange={(e) =>
                    setPicked(new Set(e.target.checked ? ready.map((row) => row.index) : []))
                  }
                />
                {l.select}
              </label>
            </div>
            <button
              type="button"
              className={btnPrimary}
              data-testid="transfer-apply"
              onClick={apply}
              disabled={busy || blocked || !picked.size}
            >
              <Import size={17} />
              {l.import} · {picked.size}
            </button>
          </div>
          <div className="divide-y divide-border">
            {plan.items.map((row) => {
              const i = row.index;
              const slug = slugs[i];
              const duplicate = selectable(row) && clashes(row);
              return (
                <div
                  key={i}
                  data-testid={'transfer-row-' + i}
                  className="flex items-start gap-3 p-4 sm:px-6"
                >
                  <input
                    type="checkbox"
                    className={checkboxClass + ' mt-1 shrink-0'}
                    aria-label={row.fields?.title || String(i + 1)}
                    checked={picked.has(i)}
                    disabled={!selectable(row) || busy}
                    onChange={(e) => {
                      const next = new Set(picked);
                      if (e.target.checked) next.add(i);
                      else next.delete(i);
                      setPicked(next);
                    }}
                  />
                  <div className="grid min-w-0 flex-1 gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,42%)]">
                    <div className="min-w-0 [overflow-wrap:anywhere]">
                      <div className="text-sm font-semibold flex flex-wrap gap-2 items-center">
                        {row.type && (
                          <span dir="ltr" className={badgeMuted}>
                            {row.type}
                          </span>
                        )}
                        {row.fields?.title || '#' + (i + 1)}
                      </div>
                      {row.issue && row.issue !== 'duplicate' && (
                        <p className="text-sm text-muted mt-1">
                          {l[row.issue]} {row.errors?.map((item) => item.field).join(', ')}
                        </p>
                      )}
                      {row.fields && <PreviewToggle fields={row.fields} />}
                    </div>
                    {selectable(row) && (
                      <div>
                        <label className={labelClass} htmlFor={'import-slug-' + i}>
                          {t('contentForm.slug')}
                        </label>
                        <input
                          className={inputSmClass}
                          id={'import-slug-' + i}
                          dir="ltr"
                          maxLength={255}
                          disabled={busy}
                          value={slug}
                          aria-invalid={duplicate || !validSlug(slug)}
                          onChange={(e) => {
                            const value = e.target.value;
                            setSlugs((old) => old.map((s, j) => (j === i ? value : s)));
                            setError('');
                          }}
                        />
                        {duplicate && (
                          <p className={badgeWarning + ' mt-2 !whitespace-normal'}>{l.duplicate}</p>
                        )}
                        {!validSlug(slug) && (
                          <p className="mt-1 text-sm text-danger" dir="ltr">
                            a–z · 0–9 · example-slug
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}
      {created.length > 0 && (
        <section className={cardClass + ' p-4 sm:p-6 space-y-4'} data-testid="transfer-complete">
          <h2 className={cardTitleClass + ' flex items-center gap-2'} role="status">
            <CheckCircle2 size={19} className="text-success" />
            {l.done} · {created.length}
          </h2>
          {created.map((row) => (
            <Link
              key={row.id}
              href={'/content/edit?' + new URLSearchParams({ type: row.type, slug: row.slug })}
              className="flex gap-2 text-sm text-primary items-center hover:underline"
            >
              <FileText size={16} className="shrink-0" />
              <span dir="ltr" className="[overflow-wrap:anywhere]">
                {row.type}/{row.slug}
              </span>
              <ArrowUpRight size={15} />
            </Link>
          ))}
        </section>
      )}
    </div>
  );
}
