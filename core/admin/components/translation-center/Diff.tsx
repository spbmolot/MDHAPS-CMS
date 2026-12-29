'use client';

import { FileDiff } from 'lucide-react';
import { memo, useEffect, useState } from 'react';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import { btnSmSecondary } from '@/components/ui';
import { diffLabels } from './DiffLabels';
import { fieldText, highlightChange, plainText } from './DiffText';

type Change = {
  path: string;
  kind?: 'added' | 'removed' | 'changed';
  before: unknown;
  after: unknown;
  translated: unknown;
};

type Comparison = {
  version: number;
  source_version: number | null;
  history_available: boolean;
  changes: Change[];
  truncated: boolean;
};

type Props = {
  contentType: string;
  slug: string;
  language: string;
  sourceVersion: number | null;
  currentVersion: number;
  fieldLabels?: ReadonlyMap<string, string>;
};

function ChangeRow({
  change,
  label,
  language,
}: {
  change: Change;
  label?: string;
  language: string;
}) {
  const { locale } = useI18n();
  const l = diffLabels[locale];
  const [open, setOpen] = useState(false);
  const { prefix, suffix, removed, added } = highlightChange(change.before, change.after);
  const translated = plainText(fieldText(change.translated));
  const long =
    prefix.length > 80 ||
    suffix.length > 80 ||
    [removed, added, translated].some((s) => s.length > 180);
  const start = !open && prefix.length > 80 ? '…' + prefix.slice(-80) : prefix;
  const end = !open && suffix.length > 80 ? suffix.slice(0, 80) + '…' : suffix;
  const clip = (text: string) => (!open && text.length > 180 ? text.slice(0, 180) + '…' : text);
  const cell = 'min-w-0 whitespace-pre-wrap leading-6 [overflow-wrap:anywhere]';
  const heading = 'mb-1 text-xs font-medium text-muted';

  return (
    <li data-testid={'translation-change-' + change.path} className="py-3">
      <div className="mb-2 flex items-center justify-between gap-2">
        <bdi title={change.path} className="font-semibold [overflow-wrap:anywhere]">
          {label ||
            change.path
              .split('.')
              .map((v) => (/^\d+$/.test(v) ? Number(v) + 1 : v))
              .join(' / ')}
        </bdi>
        {long && (
          <button
            type="button"
            className="shrink-0 text-xs font-medium text-primary hover:underline"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            {open ? l.less : l.more}
          </button>
        )}
      </div>
      <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,11rem),1fr))] gap-3">
        <div className="min-w-0">
          <dt className={heading}>{l.before}</dt>
          <dd dir="auto" className={cell}>
            {start}
            {removed && (
              <del className="rounded bg-danger/10 px-0.5 font-semibold text-danger">
                {clip(removed)}
              </del>
            )}
            {end}
            {!prefix && !suffix && !removed && '—'}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className={heading}>{l.after}</dt>
          <dd dir="auto" className={cell}>
            {start}
            {added && (
              <ins className="rounded bg-success/10 px-0.5 font-semibold text-success no-underline">
                {clip(added)}
              </ins>
            )}
            {end}
            {!prefix && !suffix && !added && '—'}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className={heading}>
            {l.translation} <bdi className="uppercase">{language}</bdi>
          </dt>
          <dd dir="auto" lang={language} className={cell}>
            {clip(translated) || '—'}
          </dd>
        </div>
      </dl>
    </li>
  );
}

function Compare({
  path,
  language,
  fieldLabels,
}: Pick<Props, 'language' | 'fieldLabels'> & { path: string }) {
  const { locale, t } = useI18n();
  const l = diffLabels[locale];
  const [results, setResults] = useState<Comparison | 'error'>();
  const [attempt, setAttempt] = useState(0);
  const [all, setAll] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      try {
        const response = await apiFetch(path, { signal });
        if (!response.ok) throw Error();
        const comparison: Comparison = await response.json();
        if (!signal.aborted) setResults(comparison);
      } catch {
        if (!signal.aborted) setResults('error');
      }
    }
    void load();
    return () => controller.abort();
  }, [path, attempt]);

  if (!results)
    return (
      <p role="status" className="text-sm text-muted">
        {t('common.loading')}
      </p>
    );
  if (results === 'error')
    return (
      <div role="alert" className="flex flex-wrap items-center gap-2 text-sm text-warning">
        {l.failed}
        <button
          className={btnSmSecondary}
          type="button"
          onClick={() => {
            setResults(undefined);
            setAttempt((n) => n + 1);
          }}
        >
          {t('dashboard.refresh')}
        </button>
      </div>
    );
  if (!results.history_available) return <p className="text-sm text-warning">{l.unavailable}</p>;
  const { changes, source_version, version } = results;
  if (!changes.length) return <p className="text-sm text-muted">{l.equal}</p>;

  return (
    <div
      data-testid="source-diff"
      className="min-w-0 rounded-xl border border-border bg-surface px-4 py-1 text-sm text-foreground"
    >
      <div className="flex flex-wrap items-center gap-2 border-b border-border py-3">
        <FileDiff size={16} aria-hidden className="text-primary" />
        <span className="font-semibold">{l.changes}</span>
        <bdi
          dir="ltr"
          className="rounded-md bg-surface-muted px-2 py-0.5 text-xs font-medium text-muted"
        >
          v{source_version} → v{version}
        </bdi>
      </div>
      <ul className="divide-y divide-border">
        {(all ? changes : changes.slice(0, 3)).map((change, index) => (
          <ChangeRow
            key={JSON.stringify([change.path, change.kind, index])}
            change={change}
            language={language}
            label={fieldLabels?.get(change.path)}
          />
        ))}
      </ul>
      {changes.length > 3 && (
        <button
          type="button"
          className={btnSmSecondary + ' mb-2'}
          aria-expanded={all}
          onClick={() => setAll(!all)}
        >
          {all ? l.less : l.more + ' (' + (changes.length - 3) + ')'}
        </button>
      )}
      {results.truncated && <p className="mb-3 text-xs text-warning">{l.truncated}</p>}
    </div>
  );
}

function Diff({ contentType, slug, language, sourceVersion, currentVersion, fieldLabels }: Props) {
  const { locale } = useI18n();
  if (sourceVersion === currentVersion) return null;
  if (sourceVersion == null)
    return <p className="text-sm text-warning">{diffLabels[locale].unavailable}</p>;
  const path =
    '/api/i18n/center/' + [contentType, slug, language].map(encodeURIComponent).join('/');
  return (
    <Compare
      key={[path, sourceVersion, currentVersion].join(':')}
      path={path}
      language={language}
      fieldLabels={fieldLabels}
    />
  );
}

export default memo(Diff);
