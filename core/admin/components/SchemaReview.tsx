'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { CheckCircle2, AlertTriangle, X } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { parseApiErrorDetail } from '@/lib/apiError';
import { useI18n } from '@/lib/i18n';
import { schemaLabels } from '@/lib/schemaLabels';
import {
  alertError,
  alertSuccess,
  alertWarning,
  btnDanger,
  btnPrimary,
  btnSecondary,
  cardClass,
} from '@/components/ui';

type Definitions = Record<string, Record<string, unknown>>;
export type SchemaPlan =
  | { action: 'edit'; name: string; revision: string; data: object }
  | { action: 'delete'; name: string; revision: string }
  | { action: 'import'; data: Definitions };

interface Example {
  type: string;
  field: string | null;
  slug: string | null;
  locale: string | null;
  reason: 'required' | 'mismatch' | 'inUse' | 'removed' | 'missing';
  message: string;
}

interface Preview {
  compatible: boolean;
  changes: {
    name: string;
    operation: 'create' | 'update' | 'delete';
    updated_at: string | null;
    records: number;
    translations: number;
    references: number;
    blocked_records: number;
    blocked_translations: number;
    blocked_references: number;
    examples: Example[];
  }[];
}

function send(plan: SchemaPlan, confirmed?: Preview, signal?: AbortSignal) {
  const base = '/api/content-types/';
  if (plan.action === 'delete') {
    const path = base + encodeURIComponent(plan.name);
    if (!confirmed) return apiFetch(path + '/dependencies', { signal });
    return apiFetch(path + '?expected_updated_at=' + encodeURIComponent(plan.revision), {
      method: 'DELETE',
    });
  }
  const params = new URLSearchParams();
  if (!confirmed) params.set('dry_run', 'true');
  let body = plan.data;
  let path = 'import';
  if (plan.action === 'edit') {
    path = encodeURIComponent(plan.name);
    params.set('expected_updated_at', plan.revision);
  } else if (confirmed) {
    // Tie each imported type to the exact revision reviewed by this user.
    body = Object.fromEntries(
      confirmed.changes.map((change) => [
        change.name,
        { ...plan.data[change.name], expected_updated_at: change.updated_at },
      ])
    );
  }
  return apiFetch(base + path + '?' + params, {
    signal,
    method: plan.action === 'edit' ? 'PUT' : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

interface Props {
  plan: SchemaPlan;
  onCancel: () => void;
  onApplied: () => void;
}

export default function SchemaReview({ plan, onCancel, onApplied }: Props) {
  const { locale, t } = useI18n();
  const labels = schemaLabels[locale];
  const dialog = useRef<HTMLDialogElement>(null);
  const [result, setResult] = useState<Preview | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const fallback = t('contentTypeEdit.saveFailed');

  useEffect(() => {
    const el = dialog.current!;
    const abort = new AbortController();
    el.showModal();
    setResult(null);
    setFailure(null);
    async function review() {
      try {
        const response = await send(plan, undefined, abort.signal);
        const data = await response.json();
        if (abort.signal.aborted) return;
        if (!response.ok) {
          const error = parseApiErrorDetail(data.detail, fallback);
          setFailure(error.code === 'schema_changed' ? labels.stale : error.message);
          return;
        }
        setResult(data);
      } catch {
        if (!abort.signal.aborted) setFailure(fallback);
      }
    }
    void review();
    return () => {
      abort.abort();
      el.close();
    };
  }, [plan, fallback, labels.stale]);

  async function apply() {
    if (saving || !result?.compatible || failure) return;
    setSaving(true);
    try {
      const response = await send(plan, result);
      if (response.ok) {
        onApplied();
        return;
      }
      const data = await response.json();
      if (data.detail?.code === 'schema_incompatible') {
        setResult(data.detail);
      } else {
        const error = parseApiErrorDetail(data.detail, fallback);
        setFailure(error.code === 'schema_changed' ? labels.stale : error.message);
      }
    } catch {
      setFailure(fallback);
    } finally {
      setSaving(false);
    }
  }

  const action =
    plan.action === 'delete'
      ? t('common.delete')
      : plan.action === 'import'
        ? labels.import
        : t('common.saveChanges');

  return (
    <dialog
      ref={dialog}
      aria-labelledby="schema-review-title"
      className={`${cardClass} max-w-2xl w-[94vw] max-h-[90vh] p-0 shadow-pop text-foreground backdrop:bg-black/60`}
      onCancel={(event) => {
        event.preventDefault();
        if (!saving) onCancel();
      }}
    >
      <div className="flex flex-col max-h-[90vh]">
        <header className="p-5 flex justify-between items-center border-b border-border">
          <h2 className="text-xl font-semibold" id="schema-review-title">
            {labels.check}
          </h2>
          <button type="button" aria-label={t('common.close')} onClick={onCancel} disabled={saving}>
            <X className="w-5 h-5" />
          </button>
        </header>
        <div className="overflow-y-auto p-5 space-y-4">
          {failure ? (
            <p role="alert" className={alertError}>
              {failure}
            </p>
          ) : !result ? (
            <p role="status">{t('common.loading')}</p>
          ) : (
            <>
              {result.compatible ? (
                <div
                  role="status"
                  className={`flex gap-2 ${plan.action === 'delete' ? alertWarning : alertSuccess}`}
                >
                  {plan.action === 'delete' ? (
                    <>
                      <AlertTriangle className="shrink-0 w-5 h-5" />
                      {t('contentTypes.confirmDelete', { name: plan.name })}
                    </>
                  ) : (
                    <>
                      <CheckCircle2 className="shrink-0 w-5 h-5" />
                      {labels.ready}
                    </>
                  )}
                </div>
              ) : (
                <p role="alert" className={alertError}>
                  {labels.conflict}
                </p>
              )}
              {result.changes.map((change) => {
                const stats = [
                  [t('content.title'), change.records, change.blocked_records],
                  [t('translations.title'), change.translations, change.blocked_translations],
                  [labels.links, change.references, change.blocked_references],
                ] as const;
                return (
                  <section key={change.name} className={`${cardClass} p-4 space-y-3`}>
                    <h3 className="font-semibold break-all">
                      <bdi>{change.name}</bdi>
                      <span className="ms-2 text-xs text-muted">
                        {change.operation === 'delete'
                          ? t('common.delete')
                          : change.operation === 'create'
                            ? t('common.create')
                            : t('common.edit')}
                      </span>
                    </h3>
                    <dl className="grid gap-3 sm:grid-cols-3">
                      {stats.map(([name, count, issues]) => (
                        <div key={name} className="text-sm">
                          <dt className="text-muted">{name}</dt>
                          <dd className="font-medium">{count}</dd>
                          {issues > 0 && (
                            <dd className="text-danger">
                              {labels.issues} · {issues}
                            </dd>
                          )}
                        </div>
                      ))}
                    </dl>
                    {change.examples.length > 0 && (
                      <ul className="border-t border-border pt-3 space-y-2 text-sm">
                        {change.examples.map((example, i) => (
                          <li key={i} className="flex flex-wrap gap-x-2 break-all">
                            {example.slug ? (
                              <Link
                                href={
                                  '/content/edit?type=' +
                                  encodeURIComponent(example.type) +
                                  '&slug=' +
                                  encodeURIComponent(example.slug)
                                }
                                className="text-primary underline"
                                target="_blank"
                                rel="noreferrer"
                              >
                                <bdi>{example.slug}</bdi>
                              </Link>
                            ) : (
                              <bdi>{example.type}</bdi>
                            )}
                            {example.locale && <bdi>{example.locale}</bdi>}
                            {example.field && <code dir="ltr">{example.field}</code>}
                            <span className="text-muted break-normal" title={example.message}>
                              {labels[example.reason]}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </section>
                );
              })}
              {result.changes.some((change) =>
                change.examples.some((item) => item.reason === 'required')
              ) && <p className="text-sm text-muted">{labels.hint}</p>}
            </>
          )}
        </div>
        <footer className="border-t border-border p-5 flex flex-wrap justify-end gap-3">
          <button className={btnSecondary} type="button" onClick={onCancel} disabled={saving}>
            {t('common.cancel')}
          </button>
          {!failure && result?.compatible && (
            <button
              type="button"
              disabled={saving}
              onClick={apply}
              className={plan.action === 'delete' ? btnDanger : btnPrimary}
            >
              {saving ? t('common.saving') : action}
            </button>
          )}
        </footer>
      </div>
    </dialog>
  );
}
