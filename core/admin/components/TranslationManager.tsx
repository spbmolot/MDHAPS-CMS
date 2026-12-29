'use client';

import Link from 'next/link';
import { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, Globe, X } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useAccess } from '@/lib/access';
import { parseApiErrorResponse } from '@/lib/apiError';
import { announceTranslationChange } from '@/lib/translationUpdates';
import type { FieldDefinition } from '@/lib/contentTypes';
import { linkedDraft } from '@/lib/blockIdentity';
import {
  applyTranslation,
  clearFieldErrors,
  isObject,
  originalText,
  requiredErrors,
  translationText,
  type FieldErrors,
  type FieldValues,
} from '@/lib/fieldValues';
import { useI18n, useT } from '@/lib/i18n';
import ContentFields from '@/components/ContentFields';
import Diff from '@/components/translation-center/Diff';
import PluginActionPanels from '@/components/PluginActionPanels';
import { diffLabels } from '@/components/translation-center/DiffLabels';
import PluginActionButtons from '@/components/PluginActionButtons';
import {
  alertError,
  alertWarning,
  badgeMuted,
  badgeSuccess,
  badgeWarning,
  btnSecondary,
  btnSmDanger,
  btnSmSecondary,
  cardClass,
  inputSmClass,
} from '@/components/ui';

interface Locale {
  id: string;
  code: string;
  name: string;
  native_name: string;
  is_default: boolean;
  direction: string;
}

interface Translation {
  id: string;
  version: number;
  source_version: number | null;
  content_id: string;
  locale_code: string;
  locale_name: string;
  fields: FieldValues;
  meta: FieldValues | null;
  status: string;
  progress: number;
  created_at: string;
  updated_at: string;
}

type Side = 'draft' | 'saved';

/** Merge whole top-level fields. Combining individual array indices after a
 * reorder could move translated text onto a different card or block. */
function TranslationConflict({
  base,
  current,
  draft,
  status,
  fields,
  statusLabel,
  onApply,
}: {
  base: Translation | null;
  current: Translation | null;
  draft: FieldValues;
  status: string;
  fields: FieldDefinition[];
  statusLabel: (value: string) => string;
  onApply: (values: FieldValues, status: string) => void;
}) {
  const t = useT();
  const [choices, setChoices] = useState<Record<string, Side>>({});
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    panel.current?.focus();
  }, []);

  if (!current) {
    return (
      <div ref={panel} tabIndex={-1} data-testid="translation-conflict" className={alertWarning}>
        <p role="alert">{t('translations.deleted')}</p>
        <button
          type="button"
          className={`${btnSmSecondary} mt-3`}
          onClick={() => onApply(draft, 'draft')}
        >
          {t('translations.recreate')}
        </button>
      </div>
    );
  }

  const format = (value: unknown) =>
    typeof value === 'string' && value ? value : (JSON.stringify(value, null, 2) ?? '—');
  const changes: {
    name: string | null;
    key: string;
    label: string;
    draft: string;
    saved: string;
    choice?: Side;
  }[] = [];
  function compare(
    name: string | null,
    label: string,
    before: unknown,
    ours: unknown,
    saved: unknown
  ) {
    const key = name === null ? 'status' : 'fields.' + name;
    const a = JSON.stringify(ours);
    const b = JSON.stringify(saved);
    if (a === b) return;
    // Only preselect unambiguous changes. New translations that collided on
    // creation have no shared base, so require a choice for every difference.
    const initial = JSON.stringify(before);
    const inferred = !base
      ? undefined
      : initial === a
        ? 'saved'
        : initial === b
          ? 'draft'
          : undefined;
    changes.push({
      name,
      key,
      label,
      draft: name === null ? statusLabel(String(ours)) : format(ours),
      saved: name === null ? statusLabel(String(saved)) : format(saved),
      choice: choices[key] ?? inferred,
    });
  }
  compare(null, t('contentForm.status'), base?.status, status, current.status);
  for (const name of new Set([...Object.keys(draft), ...Object.keys(current.fields)])) {
    const label = fields.find((field) => field.name === name)?.label ?? name;
    compare(name, label, base?.fields[name], draft[name], current.fields[name]);
  }

  return (
    <div
      ref={panel}
      tabIndex={-1}
      data-testid="translation-conflict"
      className={`${alertWarning} space-y-3`}
    >
      <p role="alert">{t('translations.conflict', { version: current.version })}</p>
      {changes.map((row) => (
        <fieldset
          key={row.key}
          data-testid={`resolve-${row.key}`}
          className="min-w-0 text-foreground"
        >
          <legend className="mb-1 font-medium">{row.label}</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {(['draft', 'saved'] as const).map((side) => (
              <label
                key={side}
                className={`min-w-0 cursor-pointer rounded-lg border bg-surface p-3 ${row.choice === side ? 'border-primary' : 'border-border'}`}
              >
                <span className="flex items-center gap-2 font-medium">
                  <input
                    type="radio"
                    name={row.key}
                    value={side}
                    checked={row.choice === side}
                    onChange={() => setChoices((prev) => ({ ...prev, [row.key]: side }))}
                  />
                  {side === 'draft' ? t('translations.yours') : t('translations.latest')}
                </span>
                <span
                  dir="auto"
                  className="mt-2 block max-h-48 overflow-auto whitespace-pre-wrap break-words"
                >
                  {row[side]}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <button
        type="button"
        className={btnSmSecondary}
        disabled={changes.some((row) => !row.choice)}
        onClick={() => {
          const values = { ...draft };
          let nextStatus = status;
          for (const { name, choice } of changes) {
            if (choice !== 'saved') continue;
            if (name === null) nextStatus = current.status;
            else if (Object.hasOwn(current.fields, name)) values[name] = current.fields[name];
            else delete values[name];
          }
          onApply(values, nextStatus);
        }}
      >
        {t('translations.resolve')}
      </button>
    </div>
  );
}

interface TranslationManagerProps {
  contentId: string;
  contentType: string;
  slug: string;
  initialLanguage: string | null;
  sourceVersion: number;
  fields: FieldDefinition[];
  originalFields: FieldValues;
  onTranslationSaved?: () => void;
}

/** Small rounded badge with the locale code — reliable on every platform (flag emoji are not). */
function LocaleBadge({ code }: { code: string }) {
  return (
    <span className="inline-flex items-center justify-center min-w-[2rem] px-1.5 py-0.5 rounded-md bg-primary/10 text-primary text-xs font-semibold uppercase tracking-wide">
      {code}
    </span>
  );
}

export default function TranslationManager({
  contentId,
  contentType,
  slug,
  initialLanguage,
  sourceVersion,
  fields: allFields,
  originalFields,
  onTranslationSaved,
}: TranslationManagerProps) {
  const fields = useMemo(() => allFields.filter((field) => !field.shared), [allFields]);
  const { t, locale } = useI18n();
  const labels = diffLabels[locale];
  const { can, canVisit } = useAccess();
  const [translations, setTranslations] = useState<Translation[]>([]);
  const [missingLocales, setMissingLocales] = useState<Locale[]>([]);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState(!!initialLanguage);
  const panel = useRef<HTMLDivElement>(null);
  const requestedLanguage = useRef(initialLanguage);
  // Only a persisted original can be the reference for a saved translation.
  const [source, setSource] = useState({ fields: originalFields, version: sourceVersion });
  const [sourceConflict, setSourceConflict] = useState<'review' | 'failed' | null>(null);
  const sourceAlert = useRef<HTMLDivElement>(null);
  const [editingLocale, setEditingLocale] = useState<string | null>(null);
  const [base, setBase] = useState<Translation | null>(null);
  const [conflict, setConflict] = useState<{ current: Translation | null } | null>(null);
  const [editingFields, setEditingFields] = useState<FieldValues>({});
  const [status, setStatus] = useState('draft');
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [saving, setSaving] = useState(false);
  const latestDraft = useRef<FieldValues | null>(null);
  useEffect(() => {
    latestDraft.current = saving || conflict ? null : editingFields;
  }, [editingFields, saving, conflict]);
  const encodedContentType = encodeURIComponent(contentType);
  const encodedSlug = encodeURIComponent(slug);
  const translationsPath = `/api/i18n/content/${encodedContentType}/${encodedSlug}/translations`;

  const fetchTranslations = async (signal?: AbortSignal): Promise<Translation[] | null> => {
    try {
      const res = await apiFetch(translationsPath, { signal });
      if (res.ok) {
        const data = await res.json();
        if (signal?.aborted) return null;
        setTranslations(data.items || []);
        setMissingLocales(data.missing_locales || []);
        return data.items;
      }
    } catch (err) {
      if (!signal?.aborted) console.error('Failed to fetch translations:', err);
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
    return null;
  };

  useEffect(() => {
    if (expanded && translations.length === 0 && missingLocales.length === 0) {
      const controller = new AbortController();
      void fetchTranslations(controller.signal);
      return () => controller.abort();
    }
    return undefined;
  }, [expanded]);

  const handleStartTranslation = (locale: Locale) => {
    setBase(null);
    setConflict(null);
    setStatus('draft');
    setError(null);
    setFieldErrors({});
    setEditingLocale(locale.code);
    // A translated list replaces the whole original, including non-text subfields.
    const available = fields.filter((field) => Object.hasOwn(source.fields, field.name));
    setEditingFields(
      structuredClone(
        Object.fromEntries(available.map((field) => [field.name, source.fields[field.name]]))
      )
    );
  };

  const handleEditTranslation = (translation: Translation) => {
    setBase(translation);
    setConflict(null);
    setStatus(translation.status);
    setError(null);
    setFieldErrors({});
    setEditingLocale(translation.locale_code);
    // Empty top-level objects use the original language. Treat them like absent
    // overrides so required children don't block editing another field.
    const draft = linkedDraft(fields, source.fields, translation.fields);
    for (const field of fields) {
      const value = draft[field.name];
      if (field.type === 'object' && isObject(value) && !Object.keys(value).length) {
        delete draft[field.name];
      }
    }
    setEditingFields(draft);
  };

  const canEditTranslation = (translation: Translation) =>
    can('translations:write') &&
    (translation.status !== 'published' || can('translations:publish'));

  useEffect(() => {
    const code = requestedLanguage.current;
    if (!code || !expanded || loading) return;
    requestedLanguage.current = null;
    const existing = translations.find((item) => item.locale_code === code);
    const missing = missingLocales.find((item) => item.code === code);
    if (existing && canEditTranslation(existing)) handleEditTranslation(existing);
    else if (missing && can('translations:write')) handleStartTranslation(missing);
    requestAnimationFrame(() => {
      panel.current?.focus({ preventScroll: true });
      panel.current?.scrollIntoView({ block: 'start' });
    });
  }, [expanded, loading, translations, missingLocales]);

  useEffect(() => {
    if (sourceConflict) sourceAlert.current?.focus();
  }, [sourceConflict]);

  // A source conflict is distinct from another translator changing this locale.
  // Keep the draft and require review before sending the new source version.
  async function reloadSource() {
    setSaving(true);
    try {
      const res = await apiFetch(`/api/content/${encodedContentType}/${encodedSlug}`);
      if (!res.ok) throw Error();
      const latest = await res.json();
      if (
        latest.id !== contentId ||
        !(latest.version > source.version) ||
        !isObject(latest.fields)
      ) {
        throw Error();
      }
      setSource({ fields: latest.fields, version: latest.version });
      setSourceConflict('review');
    } catch {
      setSourceConflict('failed');
    } finally {
      setSaving(false);
    }
  }

  const closeEditor = () => {
    setEditingLocale(null);
    setEditingFields({});
    setBase(null);
    setConflict(null);
    setSourceConflict(null);
    setError(null);
  };

  const handleSaveTranslation = async (confirmed = false): Promise<void> => {
    if (!editingLocale || saving || conflict || sourceConflict) return;
    setError(null);
    const errors = requiredErrors(fields, editingFields, t);
    setFieldErrors(errors);
    if (Object.keys(errors).length) return;

    setSaving(true);
    try {
      const endpoint = base
        ? `${translationsPath}/${encodeURIComponent(editingLocale)}`
        : translationsPath;

      const res = await apiFetch(endpoint, {
        method: base ? 'PUT' : 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          ...(base
            ? { expected_version: base.version, expected_id: base.id }
            : { locale_code: editingLocale }),
          expected_source_version: source.version,
          ...(confirmed && { confirm_numbers: true }),
          expected_content_id: contentId,
          fields: editingFields,
          status,
        }),
      });

      if (res.ok) {
        closeEditor();
        announceTranslationChange();
        await fetchTranslations();
        onTranslationSaved?.();
      } else if (res.status === 409) {
        const result = await parseApiErrorResponse(res, t('translations.saveFailed'));
        if (result.code === 'source_conflict') {
          await reloadSource();
          return;
        }
        const latest = await fetchTranslations();
        if (latest) {
          setConflict({
            current: latest.find((item) => item.locale_code === editingLocale) ?? null,
          });
        } else {
          setError(t('translations.saveFailed'));
        }
      } else {
        const result = await parseApiErrorResponse(res, t('translations.saveFailed'));
        if (result.code === 'review_numbers' && !confirmed) {
          if (window.confirm(labels.numbers)) await handleSaveTranslation(true);
          return;
        }
        setError(result.message);
        setFieldErrors(result.fieldErrors);
      }
    } catch (err) {
      setError(t('translations.saveFailed'));
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteTranslation = async (translation: Translation) => {
    if (saving || !confirm(t('translations.confirmDelete'))) return;

    setError(null);
    setSaving(true);
    try {
      const query = new URLSearchParams({
        expected_version: String(translation.version),
        expected_id: translation.id,
      });
      const res = await apiFetch(
        `${translationsPath}/${encodeURIComponent(translation.locale_code)}?${query}`,
        {
          method: 'DELETE',
        }
      );

      if (res.ok) announceTranslationChange();
      if (res.ok || res.status === 409) await fetchTranslations();
      if (!res.ok)
        setError(
          res.status === 409 ? t('translations.deleteConflict') : t('translations.deleteFailed')
        );
    } catch (err) {
      setError(t('translations.deleteFailed'));
    } finally {
      setSaving(false);
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'published':
        return badgeSuccess;
      case 'review':
        return badgeWarning;
      default:
        return badgeMuted;
    }
  };

  const getStatusLabel = (status: string) => {
    switch (status) {
      case 'published':
        return t('translations.statusPublished');
      case 'review':
        return t('translations.statusReview');
      default:
        return t('translations.statusDraft');
    }
  };

  const reference = useMemo(
    () => (editingLocale ? originalText(fields, source.fields) : []),
    [editingLocale, fields, source.fields]
  );
  const fieldLabels = useMemo(() => {
    // Diff paths follow the saved translation, which can order blocks differently.
    const labels = new Map(reference.map(({ path, label }) => [path, label]));
    if (base) {
      for (const { path, label } of originalText(fields, base.fields)) labels.set(path, label);
    }
    return labels;
  }, [base, fields, reference]);

  return (
    <div className={cardClass + ' scroll-mt-24'} ref={panel} tabIndex={-1}>
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() => setExpanded(!expanded)}
        className="flex w-full flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-4 text-start transition-colors hover:bg-surface-muted/60 sm:px-6"
      >
        <div className="flex items-center gap-2">
          <Globe className="w-5 h-5 text-primary" />
          <span className="text-foreground font-medium">{t('translations.title')}</span>
          {translations.length > 0 && (
            <span className="text-muted/70 text-sm">({translations.length})</span>
          )}
        </div>
        <ChevronDown
          className={`w-5 h-5 text-muted transition-transform ${expanded ? 'rotate-180' : ''}`}
        />
      </button>

      {expanded && (
        <div className="border-t border-border p-4">
          {loading ? (
            <div className="text-center py-4 text-muted">{t('translations.loading')}</div>
          ) : editingLocale && can('translations:write') ? (
            // Edit/Create Translation Form
            <form
              data-testid="translation-editor"
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                void handleSaveTranslation();
              }}
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-foreground font-medium flex items-center gap-2">
                  <LocaleBadge code={editingLocale} />{' '}
                  {t('translations.translationInto', {
                    name:
                      translations.find((tr) => tr.locale_code === editingLocale)?.locale_name ||
                      missingLocales.find((l) => l.code === editingLocale)?.name ||
                      editingLocale,
                  })}
                </h3>
                <button
                  type="button"
                  disabled={saving}
                  onClick={closeEditor}
                  aria-label={t('common.close')}
                  className="p-1 rounded-md text-muted hover:text-foreground hover:bg-foreground/5 transition-colors"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {sourceConflict && (
                <div
                  className={alertWarning + ' flex flex-wrap items-center gap-3 scroll-mt-24'}
                  role="alert"
                  ref={sourceAlert}
                  tabIndex={-1}
                  data-testid="translation-source-conflict"
                >
                  <span>{sourceConflict === 'review' ? labels.conflict : labels.sourceFailed}</span>
                  {sourceConflict === 'review' ? (
                    <button
                      type="button"
                      className={btnSmSecondary}
                      data-testid="translation-source-review"
                      onClick={() => setSourceConflict(null)}
                    >
                      {labels.review}
                    </button>
                  ) : (
                    <button
                      type="button"
                      className={btnSmSecondary}
                      disabled={saving}
                      onClick={reloadSource}
                    >
                      {t('dashboard.refresh')}
                    </button>
                  )}
                </div>
              )}

              {base && canVisit('/translations') && (
                <Diff
                  contentType={contentType}
                  slug={slug}
                  language={editingLocale}
                  sourceVersion={base.source_version}
                  currentVersion={source.version}
                  fieldLabels={fieldLabels}
                />
              )}

              <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
                <aside className="max-h-64 overflow-auto rounded-lg border border-border bg-surface-muted/50 p-4 xl:sticky xl:top-20 xl:max-h-[70vh]">
                  <h4 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">
                    {t('translations.originalLabel')} <bdi>v{source.version}</bdi>
                  </h4>
                  {reference.length === 0 && (
                    <p className="text-sm text-muted">{t('content.empty')}</p>
                  )}
                  <dl className="space-y-3 text-sm">
                    {reference.map(({ path, label, text }) => (
                      <div key={path}>
                        <dt title={path} className="break-words font-medium text-foreground">
                          {label}
                        </dt>
                        <dd
                          dir="auto"
                          className="mt-0.5 whitespace-pre-line break-words text-muted"
                        >
                          {text}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </aside>
                <div
                  className="min-w-0 space-y-4"
                  ref={(node) => {
                    if (node) node.inert = saving || !!conflict;
                  }}
                >
                  <ContentFields
                    key={editingLocale}
                    page={contentType === 'page'}
                    original={source.fields}
                    language={editingLocale || undefined}
                    fields={fields}
                    values={editingFields}
                    onChange={(name, value, path) => {
                      setEditingFields((prev) => ({ ...prev, [name]: value }));
                      setFieldErrors((prev) => clearFieldErrors(prev, path));
                    }}
                    errors={fieldErrors}
                    translation
                  />
                </div>
              </div>
              {conflict && (
                <TranslationConflict
                  base={base}
                  current={conflict.current}
                  draft={editingFields}
                  fields={fields}
                  status={status}
                  statusLabel={getStatusLabel}
                  onApply={(values, nextStatus) => {
                    setBase(conflict.current);
                    setEditingFields(values);
                    setStatus(nextStatus);
                    setError(null);
                    setConflict(null);
                  }}
                />
              )}
              {error && (
                <div role="alert" className={alertError}>
                  {error}
                </div>
              )}

              {!conflict && !sourceConflict && (
                <PluginActionPanels
                  key={editingLocale}
                  placement="translation-editor"
                  fields={fields}
                  values={editingFields}
                  source={source.fields}
                  draft={editingFields}
                />
              )}
              <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
                {/* AI actions fill the draft form only — the translator reviews and presses Save */}
                {!conflict && (
                  <PluginActionButtons
                    placement="translation-editor"
                    className="mr-auto"
                    buildPayload={() => ({
                      fields: translationText(fields, editingFields),
                      sourceLocale: 'auto',
                      targetLocale: editingLocale,
                    })}
                    onResult={(data) => {
                      if (latestDraft.current !== editingFields) {
                        setError(t('builder.translationChanged'));
                      } else if (isObject(data.fields)) {
                        setEditingFields(applyTranslation(fields, editingFields, data.fields));
                        setStatus('draft');
                        setError(null);
                        setFieldErrors({});
                      }
                    }}
                  />
                )}
                <label className="flex items-center gap-2 text-sm">
                  {t('contentForm.status')}
                  <select
                    data-testid="translation-status"
                    disabled={saving || !!conflict}
                    value={status}
                    onChange={(event) => setStatus(event.target.value)}
                    className={inputSmClass}
                  >
                    <option value="draft">{t('translations.statusDraft')}</option>
                    <option value="review">{t('translations.statusReview')}</option>
                    {can('translations:publish') && (
                      <option value="published">{t('translations.statusPublished')}</option>
                    )}
                  </select>
                </label>
                <button
                  type="button"
                  disabled={saving}
                  onClick={closeEditor}
                  className={btnSecondary}
                >
                  {t('common.cancel')}
                </button>
                <button
                  type="submit"
                  disabled={saving || !!conflict || !!sourceConflict}
                  className="inline-flex items-center justify-center px-4 py-2.5 bg-primary hover:bg-primary-hover text-primary-foreground font-medium rounded-lg shadow-sm transition-colors focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2 focus:ring-offset-surface disabled:opacity-50"
                >
                  {saving ? t('common.saving') : t('translations.saveTranslation')}
                </button>
              </div>
            </form>
          ) : (
            // Translations List
            <div className="space-y-3">
              {error && (
                <div role="alert" className={alertError}>
                  {error}
                </div>
              )}
              {translations.length > 0 && <p className="text-sm text-muted">{labels.matches}</p>}
              {/* Existing translations */}
              {translations.map((translation) => (
                <div
                  key={translation.id}
                  data-testid={`translation-${translation.locale_code}`}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border/60 bg-surface-muted/50 p-3"
                >
                  <div className="flex min-w-0 flex-wrap items-center gap-3">
                    <LocaleBadge code={translation.locale_code} />
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-foreground font-medium">
                          {translation.locale_name}
                        </span>
                        <span className={getStatusBadge(translation.status)}>
                          {getStatusLabel(translation.status)}
                        </span>
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-2">
                        <div className="w-20 h-1.5 bg-foreground/5 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-primary rounded-full"
                            style={{ width: `${translation.progress}%` }}
                          />
                        </div>
                        <span className="text-xs text-muted">
                          {labels.progress} {translation.progress}%
                        </span>
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {canEditTranslation(translation) && (
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => handleEditTranslation(translation)}
                        className={btnSmSecondary}
                      >
                        {t('common.edit')}
                      </button>
                    )}
                    {can('translations:delete') &&
                      (translation.status !== 'published' || can('translations:publish')) && (
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => handleDeleteTranslation(translation)}
                          className={btnSmDanger}
                        >
                          {t('common.delete')}
                        </button>
                      )}
                  </div>
                </div>
              ))}

              {/* Missing locales */}
              {can('translations:write') && missingLocales.length > 0 && (
                <div className="pt-3 border-t border-border/60">
                  <div className="text-sm text-muted mb-2">{t('translations.addTranslation')}</div>
                  <div className="flex flex-wrap gap-2">
                    {missingLocales.map((locale) => (
                      <button
                        key={locale.id}
                        disabled={saving}
                        type="button"
                        onClick={() => handleStartTranslation(locale)}
                        className={`${btnSmSecondary} flex items-center gap-2`}
                      >
                        <LocaleBadge code={locale.code} />
                        <span>{locale.native_name}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {translations.length === 0 && missingLocales.length === 0 && (
                <div className="text-center py-4 text-muted">
                  {t('translations.noLanguages')}
                  <br />
                  {can('locales:manage') && (
                    <Link href="/settings/locales" className="text-primary hover:underline">
                      {t('translations.configureLanguages')}
                    </Link>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
