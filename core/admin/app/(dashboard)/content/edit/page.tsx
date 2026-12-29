'use client';

import { useState, useEffect, useMemo, useRef, FormEvent } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import dynamic from 'next/dynamic';
import ContentFields, { PageBlocksLink } from '@/components/ContentFields';
import { Discussions } from '@/components/editor-tools/Discussions';
import PluginActionButtons from '@/components/PluginActionButtons';
import PluginActionPanels from '@/components/PluginActionPanels';
import { ArrowLeft, FileText, Eye, NotebookPen, Save, Search } from 'lucide-react';
import ContentSettings, {
  editorGrid,
  editorPanel,
  editorHeading,
  editorActions,
} from '@/components/ContentSettings';
import { useContentType } from '@/lib/contentTypes';
import {
  clearFieldErrors,
  requiredErrors,
  translatableTypes,
  translationText,
} from '@/lib/fieldValues';
import { apiFetch } from '@/lib/api';
import { announceSourceChange } from '@/lib/translationUpdates';
import { useAccess } from '@/lib/access';
import { useIndependentReview } from '@/components/EditorialPolicy';
import { approvalCopy } from '@/lib/approvalCopy';
import { parseApiErrorResponse } from '@/lib/apiError';
import { buildPreviewUrl, usePreviewRoute } from '@/lib/preview';
import { dateTimeLocalToIso, isoToDateTimeLocal, isScheduleRangeValid } from '@/lib/scheduling';
import { isValidSlug } from '@/lib/slug';
import { useI18n } from '@/lib/i18n';
import { catalogWarning } from '@/components/forms/catalogImpact';
import {
  alertError,
  alertWarning,
  btnPrimary,
  btnSecondary,
  cardClass,
  inputClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

const VersionHistory = dynamic(() => import('@/components/VersionHistory'), { ssr: false });
const TranslationManager = dynamic(() => import('@/components/TranslationManager'), { ssr: false });

interface Content {
  created_by: string;
  id: string;
  content_type_id: string;
  slug: string;
  status: 'draft' | 'published';
  version: number;
  publish_at: string | null;
  unpublish_at: string | null;
  fields: Record<string, any>;
  meta: Record<string, any> | null;
}

// Earlier versions of the editor copied the title and excerpt to meta on
// every create. Treat those exact copies as inherited values, so changing a
// headline doesn't leave the previous headline pinned in the SEO section.
function editableMeta(content: Content) {
  const meta = { ...content.meta };
  if (meta.title === (content.fields.title ?? content.slug)) delete meta.title;
  if (meta.description === (content.fields.excerpt ?? content.fields.meta_description)) {
    delete meta.description;
  }
  return meta;
}

function seoValue(value: unknown) {
  return typeof value === 'string' ? value.trim() || undefined : undefined;
}

export default function EditContentPage() {
  const router = useRouter();
  const { can, canEdit, canVisit, account } = useAccess();
  const independent = useIndependentReview();
  const [savedEntry, setSavedEntry] = useState<Content | null>(null);
  const protectedRelease =
    independent && (savedEntry?.status === 'published' || !!savedEntry?.publish_at);
  const editable = savedEntry && canEdit(savedEntry) && !protectedRelease;
  const { t, locale } = useI18n();
  const searchParams = useSearchParams();
  const contentType = searchParams.get('type') || 'post';
  const originalSlug = searchParams.get('slug') || '';
  const translation = searchParams.get('translation');
  const encodedContentType = encodeURIComponent(contentType);
  const encodedOriginalSlug = encodeURIComponent(originalSlug);
  const { schema, error: schemaError } = useContentType(contentType);

  // Holds every stored field, including ones the schema does not know about,
  // so saving never drops data.
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [meta, setMeta] = useState<Record<string, any>>({});
  const latest = useRef({ values, meta });
  useEffect(() => {
    latest.current = { values, meta };
  }, [values, meta]);
  const [slug, setSlug] = useState('');
  const [status, setStatus] = useState<'draft' | 'published'>('draft');
  const [publishAt, setPublishAt] = useState('');
  const [unpublishAt, setUnpublishAt] = useState('');
  const [version, setVersion] = useState(1);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [versionConflict, setVersionConflict] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [loadFailed, setLoadFailed] = useState(false);
  const [savedSnapshot, setSavedSnapshot] = useState<{
    slug: string;
    status: 'draft' | 'published';
    publishAt: string;
    unpublishAt: string;
    values: Record<string, unknown>;
    meta: Record<string, any>;
  } | null>(null);

  useEffect(() => {
    const fetchContent = async () => {
      try {
        const response = await apiFetch(
          `/api/content/${encodedContentType}/${encodedOriginalSlug}`
        );

        if (!response.ok) {
          throw new Error(t('contentForm.notFound'));
        }

        const data: Content = await response.json();
        setSavedEntry(data);
        const initialValues = data.fields || {};
        const initialMeta = editableMeta(data);
        const initialPublishAt = isoToDateTimeLocal(data.publish_at);
        const initialUnpublishAt = isoToDateTimeLocal(data.unpublish_at);
        setValues(initialValues);
        setMeta(initialMeta);
        setSlug(data.slug);
        setStatus(data.status);
        setPublishAt(initialPublishAt);
        setUnpublishAt(initialUnpublishAt);
        setVersion(data.version || 1);
        setSavedSnapshot(
          JSON.parse(
            JSON.stringify({
              slug: data.slug,
              status: data.status,
              publishAt: initialPublishAt,
              unpublishAt: initialUnpublishAt,
              values: initialValues,
              meta: initialMeta,
            })
          )
        );
      } catch (err) {
        setError(err instanceof Error ? err.message : t('contentForm.loadError'));
        setLoadFailed(true);
      } finally {
        setLoading(false);
      }
    };

    if (originalSlug) {
      fetchContent();
    } else {
      setError(t('contentForm.noContent'));
      setLoadFailed(true);
      setLoading(false);
    }
  }, [contentType, originalSlug]);

  const handleFieldChange = (name: string, value: unknown, path: string) => {
    setFieldErrors((prev) => clearFieldErrors(prev, path));
    setValues((prev) => ({ ...prev, [name]: value }));
  };

  const hasUnsavedChanges = useMemo(() => {
    if (!savedSnapshot) return false;
    return (
      JSON.stringify({ slug, status, publishAt, unpublishAt, values, meta }) !==
      JSON.stringify(savedSnapshot)
    );
  }, [savedSnapshot, slug, status, publishAt, unpublishAt, values, meta]);

  const previewRoute = usePreviewRoute(contentType, can('content:preview'));
  const canPreview = !!previewRoute;

  const handlePreview = async () => {
    setPreviewLoading(true);
    setPreviewError(null);

    try {
      const response = await apiFetch(
        `/api/content/${encodedContentType}/${encodedOriginalSlug}/preview-token`,
        {
          method: 'POST',
        }
      );
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(typeof data.detail === 'string' ? data.detail : t('content.previewError'));
      }
      if (typeof data.preview_token !== 'string' || !data.preview_token) {
        throw new Error(t('content.previewError'));
      }

      const url = buildPreviewUrl(
        previewRoute,
        originalSlug,
        data.preview_token,
        translation ?? ''
      );
      if (!url) {
        throw new Error(t('content.previewError'));
      }
      window.open(url, '_blank', 'noopener,noreferrer');
    } catch (err) {
      setPreviewError(err instanceof Error ? err.message : t('content.previewError'));
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!schema || !editable) return;

    setFieldErrors({});
    if (slug !== originalSlug && !isValidSlug(slug)) {
      setError(t('contentForm.slugInvalid'));
      return;
    }
    const errors = requiredErrors(schema.fields, values, t);
    const missing = Object.keys(errors);
    if (missing.length > 0) {
      setFieldErrors(errors);
      setError(t('contentForm.requiredEmpty', { fields: missing.join(', ') }));
      return;
    }
    if (!isScheduleRangeValid(publishAt, unpublishAt)) {
      setError(t('scheduling.invalidRange'));
      return;
    }

    setSaving(true);
    setError(null);
    setVersionConflict(false);

    try {
      if (
        savedEntry?.status === 'published' &&
        can('content:publish') &&
        ['specialist', 'service'].includes(contentType) &&
        (status !== 'published' || (unpublishAt && unpublishAt !== savedSnapshot?.unpublishAt))
      ) {
        const warning = await catalogWarning(savedEntry.id, locale);
        if (warning && !confirm(warning)) return;
      }
      const response = await apiFetch(`/api/content/${encodedContentType}/${encodedOriginalSlug}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          expected_version: version,
          slug: slug !== originalSlug ? slug : undefined,
          status: can('content:publish') ? status : undefined,
          publish_at: can('content:publish') ? dateTimeLocalToIso(publishAt) : undefined,
          unpublish_at: can('content:publish') ? dateTimeLocalToIso(unpublishAt) : undefined,
          fields: values,
          meta: {
            ...meta,
            title: seoValue(meta.title),
            description: seoValue(meta.description),
            og_title: seoValue(meta.og_title),
            og_description: seoValue(meta.og_description),
          },
        }),
      });

      if (!response.ok) {
        const apiError = await parseApiErrorResponse(response, t('contentForm.updateError'));
        if (response.status === 409 && apiError.code === 'version_conflict') {
          setVersionConflict(true);
          setSaving(false);
          return;
        }
        setFieldErrors(apiError.fieldErrors);
        throw new Error(apiError.message);
      }

      if (savedEntry && canVisit('/translations')) {
        announceSourceChange(savedEntry.id);
      }
      router.push(`/content?type=${encodeURIComponent(contentType)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('contentForm.updateError'));
      setSaving(false);
    }
  };

  const contentListPath = `/content?type=${encodeURIComponent(contentType)}`;

  if (loading || (!schema && !loadFailed)) {
    return <div className="text-center py-12 text-muted">{t('common.loading')}</div>;
  }

  const translatableFields = (schema?.fields ?? [])
    .filter((field) => translatableTypes.includes(field.type))
    .map((field) => ({ ...field, required: false }));

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className={pageTitleClass + ' [overflow-wrap:anywhere]'}>
            {editable
              ? t('contentForm.editWithType', { type: schema?.label ?? contentType })
              : slug}
          </h1>
          <p className={pageDescriptionClass}>
            {editable ? t('contentForm.editSubtitle') : t('access.readOnly')}
          </p>
          {savedEntry &&
            (can('translations:write') ||
              can('content:write') ||
              (can('content:write:own') && savedEntry.created_by === account.id)) && (
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <Link
                  className="inline-flex items-center gap-1.5 rounded-lg bg-primary/10 px-3 py-2 text-sm font-semibold text-primary hover:bg-primary/[.15]"
                  href={
                    `/content/work?type=${encodedContentType}&slug=${encodedOriginalSlug}` +
                    (translation ? `&translation=${encodeURIComponent(translation)}` : '')
                  }
                >
                  <NotebookPen size={16} aria-hidden />
                  {t('editorial.work')}
                </Link>
                {independent && (
                  <span className="text-sm text-muted">{approvalCopy[locale].work}</span>
                )}
                {editable && savedEntry.status === 'published' && (
                  <span className="text-sm text-warning">{t('editorial.live')}</span>
                )}
              </div>
            )}
        </div>
        <div className="flex flex-wrap gap-2">
          {savedEntry &&
            can('content:read') &&
            can('versions:read') &&
            can('translations:read') && (
              <Link
                className={btnSecondary}
                prefetch={false}
                href={'/dependencies?id=' + encodeURIComponent(savedEntry.id)}
              >
                {t('nav.dependencies')}
              </Link>
            )}
          <Link href={contentListPath} className={btnSecondary}>
            <ArrowLeft size={16} className="rtl:rotate-180" aria-hidden />
            {t('content.title')}
          </Link>
        </div>
      </div>

      {schemaError && <div className={`mb-6 ${alertWarning}`}>{schemaError}</div>}

      {error && <div className={`mb-6 ${alertError}`}>{error}</div>}

      {schema && !loadFailed && (
        <div className="space-y-5">
          {editable ? (
            <form id="edit-content" onSubmit={handleSubmit} className={editorGrid}>
              <div className="min-w-0 space-y-5">
                <section className={editorPanel}>
                  <h2 className={editorHeading}>
                    <FileText size={18} aria-hidden className="text-primary" />
                    {t('content.title')}
                  </h2>
                  <Discussions
                    key={savedEntry.id}
                    contentId={savedEntry.id}
                    version={version}
                    dirty={hasUnsavedChanges}
                  >
                    <ContentFields
                      page={schema.name === 'page'}
                      fields={schema.fields}
                      values={values}
                      onChange={handleFieldChange}
                      errors={fieldErrors}
                    />
                  </Discussions>
                  {schema.name === 'page' &&
                    !schema.fields.some((field) => field.name === 'blocks') && <PageBlocksLink />}
                  <PluginActionPanels
                    placement="content-editor"
                    slug={slug}
                    fields={schema.fields}
                    values={values}
                    onApply={(updated, path) => {
                      setValues(updated);
                      setFieldErrors((prev) => clearFieldErrors(prev, path));
                    }}
                  />
                </section>
                {/* SEO meta: editable overrides; AI generation overwrites them and
                the editor reviews before pressing Save */}
                <section className={editorPanel}>
                  <fieldset className="min-w-0 space-y-4">
                    <legend className={editorHeading + ' w-full'}>
                      <Search size={18} aria-hidden className="text-primary" />
                      {t('contentForm.seoSection')}
                    </legend>
                    <div>
                      <label htmlFor="meta-title" className={labelClass}>
                        {t('contentForm.metaTitle')}
                      </label>
                      <input
                        id="meta-title"
                        type="text"
                        value={typeof meta.title === 'string' ? meta.title : ''}
                        onChange={(e) => setMeta((prev) => ({ ...prev, title: e.target.value }))}
                        placeholder={seoValue(values.meta_title) ?? seoValue(values.title) ?? slug}
                        className={inputClass}
                      />
                    </div>
                    <div>
                      <label htmlFor="meta-description" className={labelClass}>
                        {t('contentForm.metaDescription')}
                      </label>
                      <textarea
                        id="meta-description"
                        rows={2}
                        value={typeof meta.description === 'string' ? meta.description : ''}
                        onChange={(e) =>
                          setMeta((prev) => ({ ...prev, description: e.target.value }))
                        }
                        placeholder={seoValue(values.meta_description) ?? seoValue(values.excerpt)}
                        className={inputClass}
                      />
                    </div>
                    <div>
                      <label htmlFor="meta-og-title" className={labelClass}>
                        {t('assistant.ogTitle')}
                      </label>
                      <input
                        id="meta-og-title"
                        className={inputClass}
                        type="text"
                        value={typeof meta.og_title === 'string' ? meta.og_title : ''}
                        onChange={(e) => setMeta((prev) => ({ ...prev, og_title: e.target.value }))}
                        placeholder={
                          seoValue(meta.title) ??
                          seoValue(values.meta_title) ??
                          seoValue(values.title) ??
                          slug
                        }
                      />
                    </div>
                    <div>
                      <label htmlFor="meta-og-description" className={labelClass}>
                        {t('assistant.ogDescription')}
                      </label>
                      <textarea
                        id="meta-og-description"
                        className={inputClass}
                        rows={2}
                        value={typeof meta.og_description === 'string' ? meta.og_description : ''}
                        onChange={(e) =>
                          setMeta((prev) => ({ ...prev, og_description: e.target.value }))
                        }
                        placeholder={
                          seoValue(meta.description) ??
                          seoValue(values.meta_description) ??
                          seoValue(values.excerpt)
                        }
                      />
                    </div>
                    <PluginActionButtons
                      placement="content-editor"
                      buildPayload={(action) => ({
                        title: typeof values.title === 'string' ? values.title : undefined,
                        fields:
                          action.plugin === 'ai-assistant'
                            ? translationText(schema.fields, values)
                            : values,
                        meta: action.plugin === 'ai-assistant' ? undefined : meta,
                      })}
                      onResult={(data) => {
                        if (latest.current.meta !== meta || latest.current.values !== values) {
                          setError(t('assistant.stale'));
                          return;
                        }
                        const generated = data.meta;
                        if (!generated || typeof generated !== 'object') return;
                        // The plugin's meta_title/meta_description are the SEO meta
                        // of the content — they live in meta.title/meta.description
                        setMeta((prev) => {
                          const next = { ...prev };
                          const generatedMeta = generated as Record<string, unknown>;
                          if (
                            typeof generatedMeta.meta_title === 'string' &&
                            generatedMeta.meta_title
                          ) {
                            next.title = generatedMeta.meta_title;
                          }
                          if (
                            typeof generatedMeta.meta_description === 'string' &&
                            generatedMeta.meta_description
                          ) {
                            next.description = generatedMeta.meta_description;
                          }
                          for (const key of ['og_title', 'og_description']) {
                            const value = generatedMeta[key];
                            if (typeof value === 'string' && value.trim()) next[key] = value;
                          }
                          return next;
                        });
                      }}
                    />
                  </fieldset>
                </section>
              </div>
              <ContentSettings
                independent={independent}
                contentType={contentType}
                originalSlug={originalSlug}
                slug={slug}
                onSlugChange={setSlug}
                status={status}
                onStatusChange={setStatus}
                publishAt={publishAt}
                unpublishAt={unpublishAt}
                onPublishAtChange={setPublishAt}
                onUnpublishAtChange={setUnpublishAt}
              />
            </form>
          ) : (
            <dl className={`${cardClass} p-6 space-y-4`}>
              {schema.fields.map((field) => {
                const value = values[field.name];
                return value == null ? null : (
                  <div key={field.name}>
                    <dt className={labelClass}>{field.label}</dt>
                    <dd className="whitespace-pre-wrap break-words">
                      {field.type === 'richtext' && typeof value === 'string'
                        ? value.replace(/<[^>]*>/g, ' ')
                        : typeof value === 'object'
                          ? JSON.stringify(value, null, 2)
                          : String(value)}
                    </dd>
                  </div>
                );
              })}
            </dl>
          )}

          <div className="space-y-3">
            {versionConflict && (
              <div role="alert" className={alertError}>
                {t('content.versionConflict')}{' '}
                <Link
                  href={`/content/edit?type=${encodedContentType}&slug=${encodedOriginalSlug}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline"
                >
                  {t('contentForm.openLatestVersion')}
                </Link>
              </div>
            )}
            {previewError && <div className={alertError}>{previewError}</div>}
            <div className={editorActions}>
              {canPreview && hasUnsavedChanges && (
                <p className="me-auto max-w-md text-sm text-muted">
                  {t('content.previewSavedOnly')}
                </p>
              )}
              {canPreview && (
                <button
                  type="button"
                  onClick={handlePreview}
                  disabled={previewLoading}
                  className={btnSecondary}
                  title={t('content.previewSavedOnly')}
                >
                  <Eye size={16} aria-hidden />
                  {previewLoading ? t('content.previewLoading') : t('content.preview')}
                </button>
              )}
              <Link href={contentListPath} className={btnSecondary}>
                {t('common.cancel')}
              </Link>
              {editable && (
                <button form="edit-content" type="submit" disabled={saving} className={btnPrimary}>
                  <Save size={16} aria-hidden />
                  {saving ? t('common.saving') : t('common.saveChanges')}
                </button>
              )}
            </div>
          </div>

          {can('versions:read') && (
            <VersionHistory
              readOnly={protectedRelease}
              contentType={contentType}
              slug={originalSlug}
              currentVersion={version}
              onRestore={() => window.location.reload()}
              onVersionConflict={() => setVersionConflict(true)}
            />
          )}

          {(!independent || !can('translations:write')) &&
            can('translations:read') &&
            savedEntry &&
            savedEntry.slug === originalSlug && (
              <TranslationManager
                key={JSON.stringify([savedEntry.id, translation])}
                contentId={savedEntry.id}
                contentType={contentType}
                slug={originalSlug}
                initialLanguage={translation}
                sourceVersion={version}
                fields={translatableFields}
                originalFields={savedEntry.fields}
              />
            )}
        </div>
      )}
    </div>
  );
}
