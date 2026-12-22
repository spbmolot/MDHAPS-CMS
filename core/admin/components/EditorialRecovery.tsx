import { useState } from 'react';
import type { Draft, DraftBase, StoredDraft } from '@/lib/editorialDraft';
import { matchesBase } from '@/lib/editorialDraft';
import { useT } from '@/lib/i18n';
import { alertWarning, btnSecondary } from './ui';

function Value({ value }: { value: unknown }) {
  return (
    <pre dir="auto" className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words text-sm">
      {typeof value === 'string' && value ? value : (JSON.stringify(value, null, 2) ?? '—')}
    </pre>
  );
}

export default function EditorialRecovery({
  copy,
  current,
  disabled,
  onRecover,
  onDiscard,
}: {
  copy: StoredDraft['copy'];
  current: DraftBase;
  disabled: boolean;
  onRecover: (draft: Draft, review: boolean) => void;
  onDiscard: () => void;
}) {
  const t = useT();
  const [choices, setChoices] = useState<Record<string, 'draft' | 'saved'>>({});
  const conflict = !matchesBase(copy, current);
  const deleted = !!copy.translation_id && current.translation_id === null;
  const changedTranslation =
    copy.lang &&
    current.translation_version !== null &&
    (copy.translation_id !== current.translation_id ||
      copy.translation_version !== current.translation_version);

  // Treat a block list as one field. Combining array positions across
  // independent edits could put a translation on the wrong block.
  const changes =
    conflict && !deleted
      ? (['fields', 'meta'] as const).flatMap((group) => {
          const draft = copy.draft[group];
          const saved = current.base[group];
          return [...new Set([...Object.keys(draft), ...Object.keys(saved)])]
            .filter((name) => JSON.stringify(draft[name]) !== JSON.stringify(saved[name]))
            .map((name) => ({ group, name, key: group + '.' + name }));
        })
      : [];

  function apply() {
    const next = structuredClone(copy.draft);
    for (const { group, name, key } of changes) {
      if (choices[key] !== 'saved') continue;
      const saved = current.base[group];
      if (Object.hasOwn(saved, name)) next[group][name] = saved[name];
      else delete next[group][name];
    }
    onRecover(next, conflict || !!copy.review);
  }

  return (
    <section data-testid="editorial-recovery" className={alertWarning + ' space-y-3'}>
      <strong>
        {t('editorial.pending')} · {copy.lang || t('editorial.source')}
      </strong>
      {conflict && (
        <p role="alert">
          {deleted
            ? t('translations.deleted')
            : changedTranslation
              ? t('translations.conflict', { version: String(current.translation_version) })
              : t('editorial.compareLocal')}
        </p>
      )}
      {changes.map(({ group, name, key }) => (
        <fieldset key={key} className="min-w-0 text-foreground" disabled={disabled}>
          <legend className="mb-1 font-medium">{group === 'meta' ? key : name}</legend>
          <div className="grid gap-2 md:grid-cols-3">
            {copy.base && (
              <div className="min-w-0 rounded-lg bg-surface/60 p-3">
                {t('editorial.beforeLocal')}
                <Value value={copy.base[group][name]} />
              </div>
            )}
            {(['draft', 'saved'] as const).map((side) => (
              <label
                key={side}
                className="min-w-0 cursor-pointer rounded-lg border border-border bg-surface p-3"
              >
                <input
                  type="radio"
                  className="me-2"
                  name={key}
                  value={side}
                  checked={choices[key] === side}
                  onChange={() => setChoices((prev) => ({ ...prev, [key]: side }))}
                />
                {side === 'draft' ? t('translations.yours') : t('translations.latest')}
                <Value value={(side === 'draft' ? copy.draft : current.base)[group][name]} />
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <details open={!!deleted || (conflict && !changes.length)}>
        <summary className="cursor-pointer">{t('translations.yours')}</summary>
        <Value value={copy.draft} />
      </details>
      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          className={btnSecondary}
          disabled={disabled || changes.some(({ key }) => !choices[key])}
          onClick={apply}
        >
          {deleted
            ? t('translations.recreate')
            : conflict
              ? t('translations.resolve')
              : t('editorial.recover')}
        </button>
        <button
          type="button"
          onClick={() => confirm(t('editorial.discardLocal') + '?') && onDiscard()}
        >
          {t('editorial.discardLocal')}
        </button>
      </div>
    </section>
  );
}
