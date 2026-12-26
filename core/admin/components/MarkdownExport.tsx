'use client';

import { useState } from 'react';
import { Download } from 'lucide-react';
import type { FieldValues } from '@/lib/fieldValues';
import { useI18n } from '@/lib/i18n';
import { callPluginAction } from '@/lib/pluginActions';
import { slugify } from '@/lib/slug';
import { isMarkdownExport, usePluginActions } from './PluginActionButtons';
import { btnSmSecondary } from './ui';

export default function MarkdownExport({ values, slug }: { values: FieldValues; slug: string }) {
  const action = usePluginActions('content-editor').find(isMarkdownExport);
  const { t, locale } = useI18n();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (!action) return null;

  const download = async () => {
    setBusy(true);
    setError('');
    try {
      const result = await callPluginAction(action, {
        title: typeof values.title === 'string' ? values.title : '',
        body: typeof values.body === 'string' ? values.body : '',
      });
      if (!result.ok) {
        setError(result.message || t('pluginActions.failed'));
        return;
      }
      const { markdown } = result.data;
      if (typeof markdown !== 'string' || !markdown.trim()) {
        setError(t('pluginActions.failed'));
        return;
      }
      const link = document.createElement('a');
      link.href = URL.createObjectURL(
        new Blob([markdown], { type: 'text/markdown;charset=utf-8' })
      );
      link.download = (slugify(slug).slice(0, 200) || 'article') + '.md';
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      link.click();
    } catch {
      setError(t('pluginActions.failed'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <button type="button" disabled={busy} className={btnSmSecondary} onClick={download}>
        <Download className="w-4 h-4" aria-hidden />
        {busy ? t('pluginActions.working') : locale === 'ru' ? action.label : 'Download Markdown'}
      </button>
      {error && (
        <span role="alert" className="text-sm text-danger">
          {error}
        </span>
      )}
    </div>
  );
}
