'use client';

import { useMemo, useState } from 'react';
import { Sparkles } from 'lucide-react';
import { usePluginActions, isRewrite, isTypographer } from './PluginActionButtons';
import { actionLabel, callPluginAction } from '@/lib/pluginActions';
import {
  applyTranslation,
  translationText,
  originalText,
  type FieldValues,
} from '@/lib/fieldValues';
import type { FieldDefinition } from '@/lib/contentTypes';
import { useI18n } from '@/lib/i18n';
import { alertError, alertWarning, btnSmSecondary, inputClass, labelClass } from './ui';

const tones = ['neutral', 'friendly', 'formal', 'concise'] as const;
interface Props {
  fields: FieldDefinition[];
  values: FieldValues;
  onApply: (updated: FieldValues, path: string) => void;
}

interface Suggestion {
  path: string;
  source: FieldValues;
  text: string;
}

export default function RewriteField(props: Props) {
  const actions = usePluginActions('content-editor');
  return actions
    .filter((action) => isRewrite(action) || isTypographer(action))
    .map((action) => <RewriteControls key={action.plugin} action={action} {...props} />);
}

function RewriteControls({
  fields,
  values,
  action,
  onApply,
}: Props & { action: Parameters<typeof callPluginAction>[0] }) {
  const { t, locale } = useI18n();
  const previewOnly = isTypographer(action);
  const id = previewOnly ? 'typographer' : 'rewrite';
  const title = previewOnly
    ? locale === 'ru'
      ? 'Типограф'
      : 'Typography'
    : t('assistant.rewrite');
  const [choice, setChoice] = useState('');
  const [tone, setTone] = useState('neutral');
  const [suggestion, setSuggestion] = useState<Suggestion | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const text = useMemo(() => translationText(fields, values), [fields, values]);
  const options = useMemo(
    () => originalText(fields, values).filter((field) => text[field.path]?.trim()),
    [fields, values, text]
  );
  const path = options.some((item) => item.path === choice) ? choice : options[0]?.path;
  // An array may have been reordered, even if the selected text is identical.
  // Every editor change replaces the root object. Never apply a stale response.
  const stale = suggestion && (suggestion.source !== values || suggestion.path !== path);
  const reset = () => {
    setSuggestion(null);
    setError('');
  };

  async function request() {
    if (busy || !path) return;
    setBusy(true);
    reset();
    try {
      const response = await callPluginAction(
        action,
        previewOnly ? { text: text[path] } : { text: text[path], tone }
      );
      if (!response.ok) {
        setError(response.message || t('pluginActions.failed'));
      } else if (typeof response.data.text !== 'string' || !response.data.text.trim()) {
        setError(t('pluginActions.failed'));
      } else {
        setSuggestion({ path, source: values, text: response.data.text });
      }
    } finally {
      setBusy(false);
    }
  }

  const apply = () => {
    if (previewOnly || !suggestion || stale) return;
    onApply(
      applyTranslation(fields, values, { [suggestion.path]: suggestion.text }),
      suggestion.path
    );
    reset();
  };

  return (
    <fieldset className="rounded-lg border border-border p-4 space-y-4">
      <legend className="text-sm font-medium text-foreground px-1">{title}</legend>
      <div className="flex flex-wrap items-end gap-3">
        <label className="min-w-0 basis-52 grow">
          <span className={labelClass}>{t('assistant.field')}</span>
          <select
            id={`${id}-field`}
            value={path ?? ''}
            disabled={busy || !path}
            className={inputClass}
            onChange={(e) => {
              setChoice(e.target.value);
              reset();
            }}
          >
            {options.map((item) => (
              <option key={item.path} value={item.path}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        {!previewOnly && (
          <label className="basis-44">
            <span className={labelClass}>{t('assistant.tone')}</span>
            <select
              id="rewrite-tone"
              value={tone}
              className={inputClass}
              disabled={busy}
              onChange={(e) => {
                setTone(e.target.value);
                reset();
              }}
            >
              {tones.map((value) => (
                <option key={value} value={value}>
                  {t(`assistant.${value}`)}
                </option>
              ))}
            </select>
          </label>
        )}
        <button
          type="button"
          disabled={busy || !path}
          data-testid={`${id}-request`}
          title={action.plugin_label}
          className={btnSmSecondary}
          onClick={request}
        >
          <Sparkles className="w-4 h-4 text-primary" />
          {busy
            ? t('pluginActions.working')
            : previewOnly
              ? t('content.preview')
              : actionLabel(action, locale)}
        </button>
      </div>
      {!path && <p className="text-sm text-muted">{t('assistant.noText')}</p>}
      {error && (
        <p role="alert" className={alertError}>
          {error}
        </p>
      )}
      {suggestion && (
        <>
          <div>
            <label htmlFor={`${id}-preview`} className={labelClass}>
              {t('assistant.suggestion')}
            </label>
            <textarea
              id={`${id}-preview`}
              rows={4}
              readOnly
              value={suggestion.text}
              className={inputClass}
            />
          </div>
          {stale && (
            <p data-testid={`${id}-stale`} role="alert" className={alertWarning}>
              {t('assistant.stale')}
            </p>
          )}
          <div className="flex justify-end gap-3">
            <button type="button" onClick={reset} className={btnSmSecondary}>
              {t('common.cancel')}
            </button>
            {!previewOnly && (
              <button
                type="button"
                data-testid="rewrite-apply"
                onClick={apply}
                disabled={!!stale}
                className={btnSmSecondary}
              >
                {t('assistant.apply')}
              </button>
            )}
          </div>
        </>
      )}
    </fieldset>
  );
}
