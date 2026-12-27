'use client';

import { useState } from 'react';
import { useI18n } from '@/lib/i18n';
import { actionLabel, callPluginAction } from '@/lib/pluginActions';
import { isUtmBuilder, usePluginActions } from './PluginActionButtons';
import { btnSmSecondary, inputSmClass } from './ui';

const fields = ['url', 'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content'];

export default function UtmBuilder() {
  const action = usePluginActions('content-editor').find(isUtmBuilder);
  const { t, locale } = useI18n();
  const [values, setValues] = useState<Record<string, string>>({});
  const [preview, setPreview] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  if (!action) return null;

  const build = async () => {
    setBusy(true);
    setCopied(false);
    setError('');
    setPreview('');
    try {
      const result = await callPluginAction(action, values);
      if (!result.ok) setError(result.message || t('pluginActions.failed'));
      else if (typeof result.data.url === 'string' && /^https?:\/\//i.test(result.data.url))
        setPreview(result.data.url);
      else setError(t('pluginActions.failed'));
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    setBusy(true);
    setCopied(false);
    setError('');
    try {
      await navigator.clipboard.writeText(preview);
      setCopied(true);
    } catch {
      setError(t('pluginActions.failed'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <details className="mt-4 border-t border-border pt-3">
      <summary className="cursor-pointer text-sm font-semibold">
        {actionLabel(action, locale)}
      </summary>
      <fieldset disabled={busy} className="mt-3 grid min-w-0 gap-3 sm:grid-cols-2">
        {fields.map((key) => (
          <label key={key} className={key === 'url' ? 'sm:col-span-2' : ''}>
            <span className="block text-sm">{key === 'url' ? 'URL' : key}</span>
            <input
              className={inputSmClass}
              form=""
              dir="ltr"
              autoComplete="off"
              placeholder={key === 'url' ? 'https://example.org/' : undefined}
              maxLength={key === 'url' ? 8192 : 512}
              value={values[key] ?? ''}
              onChange={(event) => {
                setValues({ ...values, [key]: event.target.value });
                setPreview('');
                setCopied(false);
                setError('');
              }}
            />
          </label>
        ))}
        <div className="flex flex-wrap items-center gap-2 sm:col-span-2">
          <button type="button" className={btnSmSecondary} onClick={build}>
            {busy ? t('pluginActions.working') : t('content.preview')}
          </button>
          {preview && (
            <>
              <input
                form=""
                className={inputSmClass}
                aria-label="UTM URL"
                dir="ltr"
                readOnly
                value={preview}
                onFocus={(event) => event.target.select()}
              />
              <button type="button" className={btnSmSecondary} onClick={copy}>
                {t('media.copyUrl')}
              </button>
            </>
          )}
          {copied && <span role="status">{t('apiKeys.copied')}</span>}
          {error && (
            <span className="text-sm text-danger" role="alert">
              {error}
            </span>
          )}
        </div>
      </fieldset>
    </details>
  );
}
