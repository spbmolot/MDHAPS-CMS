'use client';

import { useState } from 'react';
import type { FieldDefinition } from '@/lib/contentTypes';
import { originalText, translationText, type FieldValues } from '@/lib/fieldValues';
import { useT } from '@/lib/i18n';
import { callPluginAction } from '@/lib/pluginActions';
import { isBrandCheck, usePluginActions } from './PluginActionButtons';
import { btnSmSecondary } from './ui';

type Suggestion = { path: string; found: string; preferred: string; count: number };

function isSuggestion(item: unknown): item is Suggestion {
  return (
    !!item &&
    typeof item === 'object' &&
    'path' in item &&
    typeof item.path === 'string' &&
    'found' in item &&
    typeof item.found === 'string' &&
    'preferred' in item &&
    typeof item.preferred === 'string' &&
    'count' in item &&
    typeof item.count === 'number'
  );
}

type Report = {
  source: FieldValues;
  labels: Map<string, string>;
  suggestions: Suggestion[];
  truncated: boolean;
};

export default function BrandDictionary({
  fields,
  values,
}: {
  fields: FieldDefinition[];
  values: FieldValues;
}) {
  const action = usePluginActions('content-editor').find(isBrandCheck);
  const t = useT();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [report, setReport] = useState<Report | null>(null);
  if (!action) return null;

  const check = async () => {
    setBusy(true);
    setError('');
    setReport(null);
    try {
      const editable = translationText(fields, values);
      const entries = originalText(fields, values).filter(({ path }) =>
        Object.hasOwn(editable, path)
      );
      const response = await callPluginAction(action, {
        fields: Object.fromEntries(entries.map(({ path, text }) => [path, text])),
      });
      if (!response.ok) {
        setError(response.message || t('pluginActions.failed'));
        return;
      }
      const { suggestions, truncated } = response.data;
      const labels = new Map(entries.map(({ path, label }) => [path, label]));
      if (
        !Array.isArray(suggestions) ||
        !suggestions.every(isSuggestion) ||
        suggestions.some(({ path }) => !labels.has(path)) ||
        typeof truncated !== 'boolean'
      ) {
        setError(t('pluginActions.failed'));
        return;
      }
      setReport({ source: values, labels, suggestions, truncated });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2 text-sm">
      <button type="button" className={btnSmSecondary} onClick={check} disabled={busy}>
        {busy ? t('pluginActions.working') : t('pluginActions.brandCheck')}
      </button>
      {error && (
        <p role="alert" className="text-danger">
          {error}
        </p>
      )}
      {report && report.source === values && (
        <div role="status" className="break-words">
          {!report.suggestions.length && t('pluginActions.brandClean')}
          <ul>
            {report.suggestions.map(({ path, found, preferred, count }, index) => (
              <li key={index}>
                {report.labels.get(path)}: <bdi>{found}</bdi> →{' '}
                <strong>
                  <bdi>{preferred}</bdi>
                </strong>{' '}
                (×{count})
              </li>
            ))}
          </ul>
          {report.truncated && t('pluginActions.brandLimit')}
        </div>
      )}
    </div>
  );
}
