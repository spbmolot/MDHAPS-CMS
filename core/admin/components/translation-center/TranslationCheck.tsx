import { useState } from 'react';
import { isTranslationCheck, usePluginActions } from '@/components/PluginActionButtons';
import { btnSmSecondary } from '@/components/ui';
import type { FieldDefinition } from '@/lib/contentTypes';
import { isObject, originalText, type FieldValues } from '@/lib/fieldValues';
import { useI18n } from '@/lib/i18n';
import { actionLabel, callPluginAction } from '@/lib/pluginActions';
import { diffLabels } from './DiffLabels';

type Props = { fields: FieldDefinition[]; source: FieldValues; draft: FieldValues };
type Issue = { path: string; label: string; missing: string[] };

function textMap(entries: ReturnType<typeof originalText>) {
  return Object.fromEntries(entries.map(({ path, text }) => [path, text]));
}

export default function TranslationCheck({ fields, source, draft }: Props) {
  const action = usePluginActions('translation-editor').find(isTranslationCheck);
  const { locale, t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{
    source: FieldValues;
    draft: FieldValues;
    issues: Issue[] | null;
  }>();
  if (!action) return null;

  const ru = locale === 'ru';
  const label = actionLabel(action, locale);
  const current = result?.draft === draft && result.source === source ? result.issues : undefined;

  const check = async () => {
    setBusy(true);
    setResult(undefined);
    const reference = originalText(fields, source);
    const response = await callPluginAction(action, {
      source: textMap(reference),
      draft: textMap(originalText(fields, draft)),
    });
    const missing = response.ok && response.data.missing;
    const issues: Issue[] = [];
    if (
      isObject(missing) &&
      Object.values(missing).every(
        (values) => Array.isArray(values) && values.every((v) => typeof v === 'string')
      )
    ) {
      for (const { path, label } of reference) {
        const values = missing[path];
        if (Array.isArray(values) && values.length) issues.push({ path, label, missing: values });
      }
      setResult({ source, draft, issues });
    } else {
      setResult({ source, draft, issues: null });
    }
    setBusy(false);
  };

  return (
    <section aria-label={label} className="space-y-2 text-sm">
      <button type="button" className={btnSmSecondary} disabled={busy} onClick={check}>
        {busy ? t('common.loading') : label}
      </button>
      {current === null && (
        <p role="alert" className="text-danger">
          {diffLabels[locale].failed}
        </p>
      )}
      {current &&
        (current.length ? (
          <div role="status" className="rounded-lg border border-border p-3 text-warning">
            {ru ? 'В переводе не хватает:' : 'Missing in translation:'}
            <ul>
              {current.map(({ path, label, missing }) => (
                <li key={path} className="[overflow-wrap:anywhere]">
                  <strong title={path}>{label}</strong>: <bdi>{missing.join(', ')}</bdi>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p role="status" className="text-success">
            {ru ? 'Все числа и переменные на месте.' : 'No missing numbers or placeholders.'}
          </p>
        ))}
    </section>
  );
}
