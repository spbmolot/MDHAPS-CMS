'use client';

import { useEffect, useState, FormEvent } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import PluginActionPanels from '@/components/PluginActionPanels';
import ContentFields, { BuilderTracking, PageBlocksLink } from '@/components/ContentFields';
import { BuilderPilot, BuilderResults } from '@/components/BuilderPilot';
import type { BuilderRun, Measurement } from '@/lib/builderPilot';
import { ArrowLeft, FileText, Plus } from 'lucide-react';
import ContentSettings, {
  editorGrid,
  editorPanel,
  editorHeading,
  editorActions,
} from '@/components/ContentSettings';
import { useContentType, useContentTypes } from '@/lib/contentTypes';
import { clearFieldErrors, defaultValues, requiredErrors } from '@/lib/fieldValues';
import { apiFetch } from '@/lib/api';
import { useAccess } from '@/lib/access';
import { useIndependentReview } from '@/components/EditorialPolicy';
import { approvalCopy } from '@/lib/approvalCopy';
import { parseApiErrorResponse } from '@/lib/apiError';
import { dateTimeLocalToIso, isScheduleRangeValid } from '@/lib/scheduling';
import { isValidSlug, slugify } from '@/lib/slug';
import { useI18n } from '@/lib/i18n';
import {
  alertError,
  alertWarning,
  btnPrimary,
  btnSecondary,
  inputSmClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

export default function NewContentPage() {
  const searchParams = useSearchParams();
  const typeParam = searchParams.get('type');
  const types = useContentTypes();
  const { contentTypes } = types;
  const defaultType =
    contentTypes.find((type) => type.name === 'post')?.name ?? contentTypes[0]?.name ?? 'post';
  const contentType = typeParam || defaultType;

  // A change of content type starts a new draft. Reloading the same schema
  // (e.g. on a change of interface language) must keep the current draft.
  return <NewContentForm key={contentType} contentType={contentType} types={types} />;
}

function NewContentForm({
  contentType,
  types,
}: {
  contentType: string;
  types: ReturnType<typeof useContentTypes>;
}) {
  const router = useRouter();
  const { can } = useAccess();
  const independent = useIndependentReview();
  const direct = can('content:publish') && !independent;
  const { t, locale } = useI18n();
  const { contentTypes, error: contentTypesError } = types;
  const { schema, error: schemaError } = useContentType(contentType);

  const [values, setValues] = useState<Record<string, unknown> | null>(null);
  const [slug, setSlug] = useState('');
  const [status, setStatus] = useState<'draft' | 'published'>('draft');
  const [publishAt, setPublishAt] = useState('');
  const [unpublishAt, setUnpublishAt] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [pilot, setPilot] = useState<BuilderRun>();
  const [touched, setTouched] = useState(false);
  const [result, setResult] = useState<{ measurement: Measurement; slug: string }>();

  useEffect(() => {
    if (schema) setValues((draft) => draft ?? defaultValues(schema.fields));
  }, [schema]);

  const handleFieldChange = (name: string, value: unknown, path: string) => {
    setTouched(true);
    // Keep the slug in sync with the title until it is edited by hand
    if (name === 'title' && typeof value === 'string') {
      const previousTitle = String(values?.title ?? '');
      if (!slug || slug === slugify(previousTitle)) {
        setSlug(slugify(value));
      }
    }
    setFieldErrors((prev) => clearFieldErrors(prev, path));
    setValues((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!schema || !values || loading) return;

    setFieldErrors({});
    if (!isValidSlug(slug)) {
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

    setLoading(true);
    setError(null);

    try {
      const response = await apiFetch(`/api/content/${encodeURIComponent(contentType)}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          content_type_id: contentType,
          slug,
          status: direct ? status : 'draft',
          publish_at: direct ? dateTimeLocalToIso(publishAt) : undefined,
          unpublish_at: direct ? dateTimeLocalToIso(unpublishAt) : undefined,
          fields: values,
        }),
      });

      if (!response.ok) {
        const apiError = await parseApiErrorResponse(response, t('contentForm.createError'));
        setFieldErrors(apiError.fieldErrors);
        throw new Error(apiError.message);
      }

      if (pilot) {
        setResult({ measurement: pilot.finish(values.blocks), slug });
        setPilot(undefined);
        return;
      }
      const type = encodeURIComponent(contentType);
      router.push(
        independent
          ? `/content/work?type=${type}&slug=${encodeURIComponent(slug)}`
          : `/content?type=${type}`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : t('contentForm.createError'));
      setLoading(false);
    }
  };

  const handleTypeChange = (nextType: string) => {
    router.replace(`/content/new?type=${encodeURIComponent(nextType)}`);
  };

  const typeOptions = contentTypes.some((type) => type.name === contentType)
    ? contentTypes
    : [
        ...contentTypes,
        {
          id: contentType,
          name: contentType,
          label: schema?.label ?? contentType,
          fields: schema?.fields ?? [],
        },
      ];
  const contentListPath = `/content?type=${encodeURIComponent(contentType)}`;

  if (result) return <BuilderResults {...result} />;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className={pageTitleClass}>
            {t('content.newWithType', { type: schema?.label ?? contentType })}
          </h1>
          <p className={pageDescriptionClass}>{t('contentForm.createSubtitle')}</p>
        </div>
        <Link href={contentListPath} className={btnSecondary}>
          <ArrowLeft size={16} className="rtl:rotate-180" aria-hidden />
          {t('content.title')}
        </Link>
      </div>

      {independent && <p className={`mb-6 ${alertWarning}`}>{approvalCopy[locale].guide}</p>}
      {contentTypesError && <div className={`mb-6 ${alertWarning}`}>{contentTypesError}</div>}

      {schemaError && <div className={`mb-6 ${alertWarning}`}>{schemaError}</div>}

      {error && <div className={`mb-6 ${alertError}`}>{error}</div>}

      {schema?.name === 'page' &&
        values &&
        schema.fields.some((field) => field.name === 'blocks' && field.type === 'blocks') && (
          <BuilderPilot run={pilot} onChange={setPilot} touched={touched} busy={loading} />
        )}

      {!schema || !values ? (
        <div className="text-center py-12 text-muted">{t('common.loading')}</div>
      ) : (
        <form
          onSubmit={handleSubmit}
          onChangeCapture={() => setTouched(true)}
          className="space-y-5"
        >
          <div className={editorGrid}>
            <section className={editorPanel}>
              <h2 className={editorHeading}>
                <FileText size={18} aria-hidden className="text-primary" />
                {t('content.title')}
              </h2>
              <BuilderTracking.Provider value={pilot}>
                <ContentFields
                  page={schema.name === 'page'}
                  fields={schema.fields}
                  values={values}
                  onChange={handleFieldChange}
                  errors={fieldErrors}
                />
              </BuilderTracking.Provider>
              <PluginActionPanels
                placement="content-editor"
                fields={schema.fields}
                values={values}
                slug={slug}
              />
              {schema.name === 'page' &&
                !schema.fields.some((field) => field.name === 'blocks') && <PageBlocksLink />}
            </section>
            <ContentSettings
              independent={independent}
              contentType={contentType}
              slug={slug}
              onSlugChange={setSlug}
              status={status}
              onStatusChange={setStatus}
              publishAt={publishAt}
              unpublishAt={unpublishAt}
              onPublishAtChange={setPublishAt}
              onUnpublishAtChange={setUnpublishAt}
            >
              <div>
                <label htmlFor="content-type" className={labelClass}>
                  {t('content.typeFilter')}
                </label>
                <select
                  id="content-type"
                  value={contentType}
                  onChange={(e) => handleTypeChange(e.target.value)}
                  className={inputSmClass}
                >
                  {typeOptions.map((type) => (
                    <option key={type.name} value={type.name}>
                      {type.label}
                    </option>
                  ))}
                </select>
              </div>
            </ContentSettings>
          </div>

          <div className={editorActions}>
            <Link href={contentListPath} className={btnSecondary}>
              {t('common.cancel')}
            </Link>
            <button type="submit" disabled={loading} className={btnPrimary}>
              <Plus aria-hidden size={16} />
              {loading ? t('common.creating') : t('common.create')}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
