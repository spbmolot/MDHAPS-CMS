'use client';

import Link from 'next/link';
import { useParams } from 'next/navigation';
import { FormEvent, useEffect, useState } from 'react';
import { ArrowLeft } from 'lucide-react';

import { apiFetch } from '@/lib/api';
import { useT } from '@/lib/i18n';
import {
  alertError,
  alertSuccess,
  btnPrimary,
  cardClass,
  inputClass,
  labelClass,
} from '@/components/ui';

interface Property {
  type: 'string' | 'number' | 'integer' | 'boolean';
  title?: string;
  description?: string;
  default?: string | number | boolean;
  enum?: (string | number)[];
  format?: 'uri' | 'email' | 'textarea' | 'password';
  minimum?: number;
  maximum?: number;
  maxLength?: number;
}

interface SettingsData {
  slug: string;
  settings: Record<string, unknown>;
  schema: { properties: Record<string, Property>; required?: string[] } | null;
}

/** Plugin settings form, rendered from the JSON schema in the plugin's manifest. */
export default function PluginSettingsPage() {
  const t = useT();
  const { slug } = useParams<{ slug: string }>();
  const [data, setData] = useState<SettingsData | null>(null);
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiFetch(`/api/plugins/${encodeURIComponent(slug)}/settings`).then(async (response) => {
      const body = await response.json().catch(() => null);
      if (!response.ok) {
        setError(body?.detail ?? t('pluginSettings.loadError'));
        return;
      }
      setData(body);
      setValues(body.settings);
    });
  }, [slug]);

  const properties = Object.entries(data?.schema?.properties ?? {});
  const required = new Set(data?.schema?.required ?? []);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSaved(false);
    // Empty inputs mean "not set" (the default applies)
    const payload = Object.fromEntries(
      Object.entries(values).filter(([, v]) => v !== '' && v !== undefined)
    );
    try {
      const response = await apiFetch(`/api/plugins/${encodeURIComponent(slug)}/settings`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) {
        setError(typeof body?.detail === 'string' ? body.detail : t('pluginSettings.saveError'));
        return;
      }
      setValues(body.settings);
      setSaved(true);
    } finally {
      setSaving(false);
    }
  };

  const input = (key: string, prop: Property) => {
    const id = `setting-${key}`;
    const value = values[key];
    const set = (v: unknown) => setValues({ ...values, [key]: v });

    if (prop.type === 'boolean') {
      return (
        <input
          id={id}
          type="checkbox"
          checked={value === true}
          onChange={(e) => set(e.target.checked)}
          className="h-5 w-5 accent-primary"
        />
      );
    }
    if (prop.enum) {
      return (
        <select
          id={id}
          value={value === undefined ? '' : String(value)}
          onChange={(e) => {
            const option = prop.enum!.find((o) => String(o) === e.target.value);
            set(option === undefined ? '' : option);
          }}
          className={inputClass}
        >
          {!required.has(key) && <option value="">—</option>}
          {prop.enum.map((option) => (
            <option key={String(option)} value={String(option)}>
              {String(option)}
            </option>
          ))}
        </select>
      );
    }
    if (prop.type === 'number' || prop.type === 'integer') {
      return (
        <input
          id={id}
          type="number"
          step={prop.type === 'integer' ? 1 : 'any'}
          min={prop.minimum}
          max={prop.maximum}
          value={value === undefined || value === null ? '' : String(value)}
          onChange={(e) => set(e.target.value === '' ? '' : Number(e.target.value))}
          className={inputClass}
        />
      );
    }
    if (prop.format === 'textarea') {
      return (
        <textarea
          id={id}
          rows={4}
          maxLength={prop.maxLength}
          value={(value as string) ?? ''}
          onChange={(e) => set(e.target.value)}
          className={inputClass}
        />
      );
    }
    return (
      <input
        id={id}
        type={
          prop.format === 'uri'
            ? 'url'
            : prop.format === 'email'
              ? 'email'
              : prop.format === 'password'
                ? 'password'
                : 'text'
        }
        maxLength={prop.maxLength}
        value={(value as string) ?? ''}
        onChange={(e) => set(e.target.value)}
        autoComplete={prop.format === 'password' ? 'new-password' : undefined}
        className={inputClass}
      />
    );
  };

  return (
    <div className="max-w-2xl">
      <div className="mb-6">
        <Link
          href="/plugins"
          className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-foreground transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          {t('pluginSettings.backToPlugins')}
        </Link>
        <h1 className="text-2xl font-bold text-foreground tracking-tight mt-2">
          {t('pluginSettings.title', { slug })}
        </h1>
      </div>

      {error && (
        <div role="alert" className={`mb-6 ${alertError}`}>
          {error}
        </div>
      )}
      {saved && (
        <div role="status" className={`mb-6 ${alertSuccess}`}>
          {t('pluginSettings.saved')}
        </div>
      )}

      {data && properties.length === 0 && (
        <p className="text-muted">{t('pluginSettings.noSettings')}</p>
      )}

      {data && properties.length > 0 && (
        <form onSubmit={save} className={`${cardClass} p-6 space-y-5`}>
          {properties.map(([key, prop]) => (
            <div key={key}>
              <label htmlFor={`setting-${key}`} className={labelClass}>
                {prop.title ?? key}
                {required.has(key) && <span className="text-danger"> *</span>}
              </label>
              {input(key, prop)}
              {prop.description && <p className="mt-1.5 text-sm text-muted">{prop.description}</p>}
            </div>
          ))}
          <div className="flex justify-end">
            <button type="submit" disabled={saving} className={btnPrimary}>
              {saving ? t('pluginSettings.saving') : t('common.save')}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
