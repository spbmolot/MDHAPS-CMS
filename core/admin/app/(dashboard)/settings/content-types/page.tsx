'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { Plus, Upload } from 'lucide-react';
import SchemaReview, { type SchemaPlan } from '@/components/SchemaReview';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import { schemaLabels } from '@/lib/schemaLabels';
import {
  alertError,
  badgeAccent,
  badgeMuted,
  btnPrimary,
  btnSecondary,
  btnSmDanger,
  btnSmSecondary,
  cardClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

interface FieldDefinition {
  name: string;
  type: string;
  label: string;
  required: boolean;
}

interface ContentType {
  id: string;
  name: string;
  label: string;
  description: string | null;
  icon: string | null;
  fields: FieldDefinition[];
  created_at: string;
  updated_at: string;
  /** Plugin that provides the type (read-only here) */
  source?: string | null;
}

export default function ContentTypesPage() {
  const { locale, t } = useI18n();
  const labels = schemaLabels[locale];
  const input = useRef<HTMLInputElement>(null);
  const [plan, setPlan] = useState<SchemaPlan | null>(null);
  const [contentTypes, setContentTypes] = useState<ContentType[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchContentTypes = async () => {
    setLoading(true);
    setError(null);

    try {
      const response = await apiFetch(`/api/content-types`);

      if (!response.ok) {
        throw new Error(t('contentTypes.fetchError'));
      }

      const data = await response.json();
      setContentTypes(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('contentTypes.loadError'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchContentTypes();
  }, []);

  const reviewImport = async (file: File) => {
    setError(null);
    try {
      const data = JSON.parse(await file.text());
      if (!data || typeof data !== 'object' || Array.isArray(data) || !Object.keys(data).length) {
        throw new Error(labels.invalid);
      }
      setPlan({ action: 'import', data });
    } catch {
      setError(labels.invalid);
    }
  };

  return (
    <div>
      <div className="flex flex-wrap gap-4 items-center justify-between mb-8">
        <div>
          <h1 className={pageTitleClass}>{t('contentTypes.title')}</h1>
          <p className={pageDescriptionClass}>{t('contentTypes.subtitle')}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <input
            ref={input}
            type="file"
            hidden
            accept=".json,application/json"
            aria-label={labels.import}
            onChange={(event) => {
              const file = event.currentTarget.files?.[0];
              event.currentTarget.value = '';
              if (file) void reviewImport(file);
            }}
          />
          <button type="button" className={btnSecondary} onClick={() => input.current?.click()}>
            <Upload className="w-4 h-4" />
            {labels.import}
          </button>
          <Link href="/settings/content-types/new" className={btnPrimary}>
            <Plus className="w-4 h-4" />
            {t('contentTypes.newType')}
          </Link>
        </div>
      </div>

      {error && <div className={`mb-6 ${alertError}`}>{error}</div>}

      {loading ? (
        <div className="text-center py-12 text-muted">{t('common.loading')}</div>
      ) : contentTypes.length === 0 ? (
        <div className="text-center py-12">
          <p className="text-muted">{t('contentTypes.empty')}</p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {contentTypes.map((ct) => (
            <div
              key={ct.id}
              className={`${cardClass} p-6 hover:border-border-strong transition-colors`}
            >
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  {/* The icon is user data (an emoji chosen for the content type) */}
                  <span className="w-10 h-10 rounded-lg bg-primary/10 flex items-center justify-center text-xl">
                    {ct.icon || '📄'}
                  </span>
                  <div>
                    <h3 className="text-lg font-medium text-foreground">{ct.label}</h3>
                    <p className="text-sm text-muted">
                      {ct.name}
                      {ct.source && (
                        <span className={`ml-2 ${badgeAccent}`}>
                          {t('contentTypes.pluginBadge', { source: ct.source })}
                        </span>
                      )}
                    </p>
                  </div>
                </div>
              </div>

              {ct.description && <p className="text-sm text-muted mb-4">{ct.description}</p>}

              <div className="mb-4">
                <p className="text-xs text-muted/70 mb-2">
                  {t('contentTypes.fieldsCount', { count: ct.fields.length })}
                </p>
                <div className="flex flex-wrap gap-1">
                  {ct.fields.slice(0, 5).map((field) => (
                    <span key={field.name} className={badgeMuted}>
                      {field.label}
                    </span>
                  ))}
                  {ct.fields.length > 5 && (
                    <span className="px-2 py-0.5 text-xs text-muted">
                      {t('contentTypes.moreFields', { count: ct.fields.length - 5 })}
                    </span>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-2 pt-4 border-t border-border/60">
                {!ct.source && (
                  <Link
                    href={`/settings/content-types/${encodeURIComponent(ct.name)}`}
                    className={`${btnSmSecondary} flex-1`}
                  >
                    {t('common.edit')}
                  </Link>
                )}
                <Link
                  href={`/content?type=${encodeURIComponent(ct.name)}`}
                  className={`${btnSmSecondary} flex-1`}
                >
                  {t('contentTypes.viewContent')}
                </Link>
                {!['post', 'page'].includes(ct.name) && !ct.source && (
                  <button
                    onClick={() =>
                      setPlan({ action: 'delete', name: ct.name, revision: ct.updated_at })
                    }
                    className={btnSmDanger}
                  >
                    {t('common.delete')}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
      {plan && (
        <SchemaReview
          plan={plan}
          onCancel={() => setPlan(null)}
          onApplied={() => {
            setPlan(null);
            void fetchContentTypes();
          }}
        />
      )}
    </div>
  );
}
