'use client';

import { useEffect, useState } from 'react';
import { useRouter, useParams } from 'next/navigation';
import Link from 'next/link';
import FieldSchemaEditor, { prepareFields } from '@/components/FieldSchemaEditor';
import SchemaReview, { type SchemaPlan } from '@/components/SchemaReview';
import type { FieldDefinition } from '@/lib/contentTypes';
import { apiFetch } from '@/lib/api';
import { parseApiErrorResponse } from '@/lib/apiError';
import { useI18n } from '@/lib/i18n';
import { schemaLabels } from '@/lib/schemaLabels';
import {
  alertError,
  badgeAccent,
  btnPrimary,
  btnSecondary,
  cardClass,
  inputClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

export default function EditContentTypePage() {
  const { locale, t } = useI18n();
  const router = useRouter();
  const params = useParams();
  const name = params.name as string;
  const isNew = name === 'new';

  const [label, setLabel] = useState('');
  const [typeName, setTypeName] = useState('');
  const [description, setDescription] = useState('');
  const [icon, setIcon] = useState('');
  const [fields, setFields] = useState<FieldDefinition[]>([]);
  // Fields that enabled plugins add: shown, but not editable or saved with the type
  const [pluginFields, setPluginFields] = useState<FieldDefinition[]>([]);
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [revision, setRevision] = useState('');
  const [plan, setPlan] = useState<SchemaPlan | null>(null);

  useEffect(() => {
    if (!isNew) {
      fetchContentType();
    }
  }, [name]);

  const fetchContentType = async () => {
    try {
      const response = await apiFetch(`/api/content-types/${encodeURIComponent(name)}`);

      if (!response.ok) {
        throw new Error(t('contentTypeEdit.notFound'));
      }

      const data = await response.json();
      setRevision(data.updated_at);
      setLabel(data.label);
      setTypeName(data.name);
      setDescription(data.description || '');
      setIcon(data.icon || '');
      setFields(data.fields.filter((f: FieldDefinition) => !f.source));
      setPluginFields(data.fields.filter((f: FieldDefinition) => f.source));
    } catch (err) {
      setError(err instanceof Error ? err.message : t('contentTypeEdit.loadFailed'));
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    try {
      const preparedFields = prepareFields(fields, t);
      const data = {
        name: isNew ? typeName : undefined,
        label,
        description: description || null,
        icon: icon || null,
        fields: preparedFields,
      };
      if (!isNew) {
        setPlan({ action: 'edit', name, revision, data });
        return;
      }

      setSaving(true);
      const response = await apiFetch('/api/content-types', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(data),
      });

      if (!response.ok) {
        const apiError = await parseApiErrorResponse(response, t('contentTypeEdit.saveFailed'));
        throw new Error(apiError.message);
      }

      router.push('/settings/content-types');
    } catch (err) {
      setError(err instanceof Error ? err.message : t('contentTypeEdit.saveFailed'));
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="text-center py-12 text-muted">{t('common.loading')}</div>;
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className={pageTitleClass}>
            {isNew ? t('contentTypeEdit.newTitle') : t('contentTypeEdit.editTitle', { label })}
          </h1>
          <p className={pageDescriptionClass}>
            {isNew ? t('contentTypeEdit.newSubtitle') : t('contentTypeEdit.editSubtitle')}
          </p>
        </div>
        <Link href="/settings/content-types" className={btnSecondary}>
          {t('common.cancel')}
        </Link>
      </div>

      {error && <div className={`mb-6 ${alertError}`}>{error}</div>}

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className={`${cardClass} p-6 space-y-4`}>
          <h2 className="text-lg font-semibold text-foreground mb-4">
            {t('contentTypeEdit.basicInfo')}
          </h2>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className={labelClass}>{t('contentTypeEdit.label')}</label>
              <input
                type="text"
                required
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                className={inputClass}
                placeholder={t('contentTypeEdit.labelPlaceholder')}
              />
            </div>

            {isNew && (
              <div>
                <label className={labelClass}>{t('contentTypeEdit.name')}</label>
                <input
                  type="text"
                  required
                  pattern="^[a-z][a-z0-9_]*$"
                  value={typeName}
                  onChange={(e) => setTypeName(e.target.value.toLowerCase())}
                  className={inputClass}
                  placeholder={t('contentTypeEdit.namePlaceholder')}
                />
                <p className="text-xs text-muted mt-1.5">{t('contentTypeEdit.nameHelp')}</p>
              </div>
            )}

            <div>
              <label className={labelClass}>{t('contentTypeEdit.icon')}</label>
              <input
                type="text"
                value={icon}
                onChange={(e) => setIcon(e.target.value)}
                className={inputClass}
                placeholder="📝"
              />
            </div>
          </div>

          <div>
            <label className={labelClass}>{t('contentTypeEdit.description')}</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
              className={`${inputClass} resize-none`}
              placeholder={t('contentTypeEdit.descriptionPlaceholder')}
            />
          </div>
        </div>

        <div className={`${cardClass} p-6`}>
          <FieldSchemaEditor
            fields={fields}
            onChange={setFields}
            offerPreset={
              typeName === 'page' && !pluginFields.some((field) => field.name === 'blocks')
            }
          />
        </div>

        {pluginFields.length > 0 && (
          <div className={`${cardClass} p-6`}>
            <h2 className="text-lg font-semibold text-foreground mb-1">
              {t('contentTypeEdit.pluginFields')}
            </h2>
            <p className="text-sm text-muted mb-4">{t('contentTypeEdit.pluginFieldsHelp')}</p>
            <ul className="space-y-2">
              {pluginFields.map((field) => (
                <li
                  key={field.name}
                  className="flex flex-wrap items-center gap-3 text-sm text-muted"
                >
                  <span className="text-foreground font-medium">{field.label}</span>
                  <span className="text-muted/70">
                    {field.name} · {field.type}
                  </span>
                  <span className={badgeAccent}>
                    {t('contentTypeEdit.pluginBadge', { source: field.source ?? '' })}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="flex items-center justify-end gap-4">
          <Link href="/settings/content-types" className={btnSecondary}>
            {t('common.cancel')}
          </Link>
          <button type="submit" disabled={saving || (!isNew && !revision)} className={btnPrimary}>
            {saving ? t('common.saving') : isNew ? t('common.create') : schemaLabels[locale].check}
          </button>
        </div>
      </form>
      {plan && (
        <SchemaReview
          plan={plan}
          onCancel={() => setPlan(null)}
          onApplied={() => {
            setSaving(true);
            setPlan(null);
            router.push('/settings/content-types');
          }}
        />
      )}
    </div>
  );
}
