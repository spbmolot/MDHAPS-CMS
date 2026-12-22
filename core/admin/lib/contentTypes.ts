'use client';

import { useEffect, useState } from 'react';
import { apiFetch } from '@/lib/api';
import { useT } from '@/lib/i18n';

export type FieldType =
  | 'text'
  | 'textarea'
  | 'richtext'
  | 'number'
  | 'boolean'
  | 'date'
  | 'datetime'
  | 'image'
  | 'file'
  | 'select'
  | 'object'
  | 'array'
  | 'blocks'
  | 'relation';

export interface BlockDefinition {
  name: string;
  label: string;
  children: FieldDefinition[];
}

export interface ScalarItem {
  type: Exclude<FieldType, 'object' | 'array' | 'blocks'>;
  options?: string[] | null;
  relation_type?: string | null;
  children?: null;
}

export interface FieldDefinition {
  shared?: boolean | null;
  name: string;
  type: FieldType;
  label: string;
  required?: boolean;
  default?: unknown;
  options?: string[] | null;
  relation_type?: string | null;
  placeholder?: string | null;
  help_text?: string | null;
  source?: string | null;
  children?: FieldDefinition[] | null;
  item?: { type?: 'object'; children: FieldDefinition[] } | ScalarItem | null;
  block_types?: BlockDefinition[] | null;
  maxItems?: number | null;
}

export interface ContentTypeSchema {
  name: string;
  label: string;
  fields: FieldDefinition[];
}

export interface ContentTypeListItem extends ContentTypeSchema {
  id: string;
  description?: string | null;
  icon?: string | null;
  created_at?: string;
  updated_at?: string;
  source?: string | null;
}

// Used when the schema cannot be loaded, so content stays editable.
const FALLBACK_FIELDS: FieldDefinition[] = [
  { name: 'title', type: 'text', label: 'Title', required: true },
  { name: 'excerpt', type: 'textarea', label: 'Excerpt' },
  { name: 'body', type: 'richtext', label: 'Content' },
];

export function useContentType(contentType: string) {
  const t = useT();
  const [schema, setSchema] = useState<ContentTypeSchema | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const fallback = { name: contentType, label: contentType, fields: FALLBACK_FIELDS };

    const fetchSchema = async () => {
      try {
        const response = await apiFetch(`/api/content-types/${encodeURIComponent(contentType)}`);
        if (!response.ok) {
          throw new Error(t('schema.notFound', { type: contentType }));
        }
        const data: ContentTypeSchema = await response.json();
        if (!cancelled) {
          setSchema(data);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setSchema(fallback);
          setError(
            t('schema.fallback', {
              message: err instanceof Error ? err.message : t('schema.loadFailed'),
            })
          );
        }
      }
    };

    fetchSchema();
    return () => {
      cancelled = true;
    };
  }, [contentType, t]);

  return { schema, error };
}

export function useContentTypes() {
  const t = useT();
  const [contentTypes, setContentTypes] = useState<ContentTypeListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    const fetchContentTypes = async () => {
      setLoading(true);
      setError(null);

      try {
        const response = await apiFetch('/api/content-types');
        if (!response.ok) {
          throw new Error(t('contentTypes.fetchError'));
        }

        const data: ContentTypeListItem[] = await response.json();
        if (!cancelled) setContentTypes(data);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : t('contentTypes.loadError'));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    fetchContentTypes();
    return () => {
      cancelled = true;
    };
  }, [t]);

  return { contentTypes, loading, error };
}
