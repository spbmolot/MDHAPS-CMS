'use client';

import { useEffect, useState } from 'react';
import { UserCheck } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import { approvalCopy } from '@/lib/approvalCopy';
import {
  alertError,
  btnSecondary,
  cardClass,
  cardTitleClass,
  helpTextClass,
} from '@/components/ui';

const endpoint = '/api/editorial/policy';
type Policy = { enabled: boolean; version: number };

function usePolicy() {
  const [policy, setPolicy] = useState<Policy>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    async function read() {
      const res = await apiFetch(endpoint, { signal: controller.signal });
      if (!res.ok) throw Error();
      const data = await res.json();
      if (typeof data.enabled !== 'boolean' || !Number.isInteger(data.version)) throw Error();
      if (!controller.signal.aborted) setPolicy(data);
    }
    void read().catch(() => {
      if (!controller.signal.aborted) setError(true);
    });
    return () => controller.abort();
  }, []);
  return { policy, setPolicy, error, setError };
}

// The API enforces the policy even when this hint could not be refreshed.
export function useIndependentReview() {
  return usePolicy().policy?.enabled === true;
}

export function EditorialPolicy() {
  const { t, locale } = useI18n();
  const l = approvalCopy[locale];
  const { policy, setPolicy, error, setError } = usePolicy();
  const [checked, setChecked] = useState<boolean>();
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  async function save() {
    if (busy || checked === undefined || !policy || checked === policy.enabled) return;
    setBusy(true);
    setSaved(false);
    try {
      const res = await apiFetch(endpoint, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: checked, version: policy.version }),
      });
      if (!res.ok) throw Error();
      setPolicy(await res.json());
      setChecked(undefined);
      setSaved(true);
      setError(false);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section
      className={cardClass + ' space-y-3 p-4 sm:p-6'}
      aria-labelledby="editorial-policy-title"
    >
      <h2 id="editorial-policy-title" className={cardTitleClass + ' flex items-center gap-2.5'}>
        <UserCheck aria-hidden className="size-5 shrink-0 text-primary" />
        {l.name}
      </h2>
      {policy && (
        <>
          <label className="flex items-start gap-2 text-sm font-medium">
            <input
              type="checkbox"
              data-testid="editorial-policy-toggle"
              className="mt-0.5 size-4 shrink-0 accent-primary"
              aria-describedby="editorial-policy-info"
              checked={checked ?? policy.enabled}
              disabled={busy}
              onChange={(event) => {
                setChecked(event.currentTarget.checked);
                setSaved(false);
              }}
            />
            {l.label}
          </label>
          <p id="editorial-policy-info" className={helpTextClass}>
            {l.description}
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              className={btnSecondary}
              data-testid="editorial-policy-save"
              disabled={busy || checked === undefined || checked === policy.enabled}
              onClick={save}
            >
              {busy ? t('common.saving') : l.save}
            </button>
            {saved && (
              <span role="status" className="text-sm text-success">
                {t('settings.saved')}
              </span>
            )}
          </div>
        </>
      )}
      {error && (
        <p className={alertError} role="alert">
          {l.error}
        </p>
      )}
    </section>
  );
}
