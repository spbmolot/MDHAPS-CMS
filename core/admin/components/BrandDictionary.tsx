'use client';

import { useState } from 'react';
import type { FieldDefinition } from '@/lib/contentTypes';
import { walkFields, type FieldValues } from '@/lib/fieldValues';
import { useT } from '@/lib/i18n';
import { callPluginAction } from '@/lib/pluginActions';
import { isBrandCheck, usePluginActions } from './PluginActionButtons';
import { btnSmSecondary } from './ui';

function richText(html: string) {
  // Parse in inert template content: preserve inline words and decode entities.
  const template = document.createElement('template');
  template.innerHTML = html;
  const content = template.content;
  content.querySelectorAll('script,style,noscript').forEach((node) => node.remove());
  content
    .querySelectorAll('p,div,li,blockquote,h1,h2,h3,h4,h5,h6,br,pre,td,th,hr')
    .forEach((node) => {
      node.before('\n');
      node.after('\n');
    });
  return (content.textContent ?? '').replace(/[ \t\u00a0]+/g, ' ');
}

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
      const labels = new Map<string, string>();
      const texts = new Map<string, string>();
      walkFields(fields, values, (field, value, path, label) => {
        if (typeof value !== 'string' || !['text', 'textarea', 'richtext'].includes(field.type))
          return;
        if (/(^|_)(url|href|src)$/i.test(field.name)) return;
        const text = (field.type === 'richtext' ? richText(value) : value).trim();
        if (!text || /^(?:[a-z][\w+.-]*:|\.{0,2}\/|www\.)\S+$/i.test(text)) return;
        labels.set(path, label);
        texts.set(path, text);
      });
      const response = await callPluginAction(action, { fields: Object.fromEntries(texts) });
      if (!response.ok) {
        setError(response.message || t('pluginActions.failed'));
        return;
      }
      const { suggestions, truncated } = response.data;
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
