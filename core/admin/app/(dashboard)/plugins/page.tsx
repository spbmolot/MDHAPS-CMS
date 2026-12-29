'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';

import { apiFetch } from '@/lib/api';
import { invalidatePluginActions } from '@/lib/pluginActions';
import { richText, useI18n, type LocaleCode } from '@/lib/i18n';
import { extensionIncompatible } from '@/lib/extensionCompatibility';
import {
  alertError,
  alertWarning,
  badgeDanger,
  badgeMuted,
  badgeSuccess,
  btnPrimary,
  btnSecondary,
  btnSmDanger,
  cardClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

interface Plugin {
  slug: string;
  name: string;
  version: string;
  author: string | null;
  description: string | null;
  is_enabled: boolean;
  is_available: boolean;
  load_error: string | null;
  hooks: string[];
  routes: { method: string; path: string; auth: string }[];
  content_types: string[];
  extra_fields: Record<string, string[]>;
  has_settings: boolean;
}

interface PluginList {
  items: Plugin[];
  host_configured: boolean;
}

async function errorText(response: Response, fallback: string, locale: LocaleCode) {
  const data = await response.json().catch(() => null);
  if (data?.detail?.code === 'extension_incompatible') return extensionIncompatible[locale];
  return typeof data?.detail === 'string' ? data.detail : fallback;
}

export default function PluginsPage() {
  const { locale, t } = useI18n();
  const [data, setData] = useState<PluginList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = async () => {
    const response = await apiFetch('/api/plugins');
    if (response.ok) setData(await response.json());
    else setError(await errorText(response, t('plugins.loadError'), locale));
  };

  useEffect(() => {
    load();
  }, []);

  const run = async (key: string, path: string, method = 'POST') => {
    setBusy(key);
    setError(null);
    try {
      const response = await apiFetch(path, { method });
      if (response.ok) invalidatePluginActions();
      else setError(await errorText(response, t('plugins.actionFailed'), locale));
      if (path === '/api/plugins/sync' && response.ok) setData(await response.json());
      else await load();
    } finally {
      setBusy(null);
    }
  };

  const plugins = data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col items-stretch gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className={pageTitleClass}>{t('plugins.title')}</h1>
          <p className={pageDescriptionClass}>{t('plugins.subtitle')}</p>
        </div>
        <button
          onClick={() => run('sync', '/api/plugins/sync')}
          disabled={busy !== null || data?.host_configured === false}
          className={btnPrimary}
        >
          <RefreshCw className={`w-4 h-4 ${busy === 'sync' ? 'animate-spin' : ''}`} />
          {busy === 'sync' ? t('plugins.syncing') : t('plugins.sync')}
        </button>
      </div>

      {error && (
        <div role="alert" className={alertError}>
          {error}
        </div>
      )}

      {data?.host_configured === false && (
        <div className={`${alertWarning} text-foreground/80`}>
          {richText(t('plugins.hostOff'), {
            hostUrl: <code className="text-warning">PLUGIN_HOST_URL</code>,
            secret: <code className="text-warning">PLUGIN_HOST_SECRET</code>,
            envFile: <code className="text-warning">core/api/.env</code>,
            service: <code className="text-warning">mdhaps-plugins</code>,
          })}
        </div>
      )}

      {!data ? (
        <div className="text-center py-12 text-muted">{t('plugins.loading')}</div>
      ) : plugins.length === 0 ? (
        <div className={`${cardClass} p-6 text-sm space-y-2`}>
          <p className="text-foreground font-medium">{t('plugins.emptyTitle')}</p>
          <p className="text-muted">
            {richText(t('plugins.emptyBody'), {
              dir: <code className="text-accent">plugins/</code>,
              service: <code className="text-accent">mdhaps-plugins</code>,
              sync: t('plugins.sync'),
            })}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {plugins.map((plugin) => {
            const broken = !plugin.is_available || !!plugin.load_error;
            return (
              <div
                key={plugin.slug}
                data-testid={`plugin-${plugin.slug}`}
                className={`${cardClass} p-6`}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-3">
                      <h3 className="text-lg font-semibold text-foreground">{plugin.name}</h3>
                      <span className="text-sm text-muted">v{plugin.version}</span>
                      {plugin.is_enabled && (
                        <span className={badgeSuccess}>{t('common.active')}</span>
                      )}
                      {!plugin.is_available && (
                        <span className={badgeMuted}>{t('plugins.notOnServer')}</span>
                      )}
                      {plugin.load_error && (
                        <span className={badgeDanger}>{t('plugins.loadErrorBadge')}</span>
                      )}
                    </div>
                    {plugin.description && (
                      <p className="text-foreground/80 mt-2">{plugin.description}</p>
                    )}
                    {plugin.load_error && (
                      <p className="text-danger text-sm mt-2">{plugin.load_error}</p>
                    )}

                    <dl className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-1 text-sm text-muted">
                      {plugin.author && (
                        <div>
                          <dt className="inline">{t('plugins.author')} </dt>
                          <dd className="inline text-foreground/80">{plugin.author}</dd>
                        </div>
                      )}
                      {plugin.hooks.length > 0 && (
                        <div>
                          <dt className="inline">{t('plugins.hooks')} </dt>
                          <dd className="inline text-foreground/80">{plugin.hooks.join(', ')}</dd>
                        </div>
                      )}
                      {plugin.routes.length > 0 && (
                        <div>
                          <dt className="inline">{t('plugins.routes')} </dt>
                          <dd className="inline text-foreground/80">
                            {plugin.routes
                              .map((r) => `${r.method} /api/ext/${plugin.slug}${r.path}`)
                              .join(', ')}
                          </dd>
                        </div>
                      )}
                      {plugin.content_types.length > 0 && (
                        <div>
                          <dt className="inline">{t('plugins.contentTypesLabel')} </dt>
                          <dd className="inline text-foreground/80">
                            {plugin.content_types.join(', ')}
                          </dd>
                        </div>
                      )}
                      {Object.keys(plugin.extra_fields).length > 0 && (
                        <div>
                          <dt className="inline">{t('plugins.addsFieldsTo')} </dt>
                          <dd className="inline text-foreground/80">
                            {Object.entries(plugin.extra_fields)
                              .map(([type, fields]) => `${type} (${fields.join(', ')})`)
                              .join('; ')}
                          </dd>
                        </div>
                      )}
                    </dl>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {plugin.has_settings && plugin.is_available && (
                      <Link
                        href={`/plugins/${encodeURIComponent(plugin.slug)}`}
                        className={btnSecondary}
                      >
                        {t('plugins.settings')}
                      </Link>
                    )}
                    {!plugin.is_available ? (
                      <button
                        onClick={() =>
                          run(
                            plugin.slug,
                            `/api/plugins/${encodeURIComponent(plugin.slug)}`,
                            'DELETE'
                          )
                        }
                        disabled={busy !== null}
                        className={btnSmDanger}
                      >
                        {t('plugins.forget')}
                      </button>
                    ) : (
                      <button
                        onClick={() =>
                          run(
                            plugin.slug,
                            `/api/plugins/${encodeURIComponent(plugin.slug)}/${plugin.is_enabled ? 'disable' : 'enable'}`
                          )
                        }
                        disabled={busy !== null || (broken && !plugin.is_enabled)}
                        className={`px-4 py-2.5 rounded-lg font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-50 ${
                          plugin.is_enabled
                            ? 'bg-foreground/5 text-foreground hover:bg-foreground/10'
                            : 'bg-primary text-primary-foreground hover:bg-primary-hover shadow-sm'
                        }`}
                      >
                        {plugin.is_enabled ? t('plugins.disable') : t('plugins.enable')}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
