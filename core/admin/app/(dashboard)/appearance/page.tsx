'use client';

import { useCallback, useEffect, useState } from 'react';
import { Check, Plus, Trash2 } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { extensionIncompatible } from '@/lib/extensionCompatibility';
import { parseApiErrorResponse } from '@/lib/apiError';
import { apiFetch } from '@/lib/api';
import {
  badgePrimary,
  btnPrimary,
  btnSecondary,
  cardClass,
  inputClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

interface ThemeInfo {
  pageBlocks: string[];
  locales: string[];
  reservedSlugs: string[];
  name: string;
  version: string;
  description: string;
  active: boolean;
}

interface LinkItem {
  label: string;
  url: string;
}

interface ThemeSettings {
  theme: string;
  siteName: string | null;
  footerText: string | null;
  socialLinks: LinkItem[];
  menus: Record<string, LinkItem[]>;
}

/**
 * Appearance: real theme discovery + activation and the theme settings the
 * site actually renders with (site name, menus, footer text, social links).
 * Everything on this page round-trips through the API — there is nothing
 * here that only pretends to save.
 */
export default function AppearancePage() {
  const { locale, t } = useI18n();
  const [themes, setThemes] = useState<ThemeInfo[]>([]);
  const [, setSettings] = useState<ThemeSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [activating, setActivating] = useState('');
  const [saving, setSaving] = useState(false);

  // Editable form state, initialised from the loaded settings
  const [siteName, setSiteName] = useState('');
  const [footerText, setFooterText] = useState('');
  const [socialLinks, setSocialLinks] = useState<LinkItem[]>([]);
  const [mainMenu, setMainMenu] = useState<LinkItem[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [themesResponse, settingsResponse] = await Promise.all([
        apiFetch('/api/themes'),
        apiFetch('/api/settings/theme'),
      ]);
      if (!themesResponse.ok) throw new Error(`themes: HTTP ${themesResponse.status}`);
      if (!settingsResponse.ok) throw new Error(`settings: HTTP ${settingsResponse.status}`);
      const themesData = await themesResponse.json();
      const settingsData: ThemeSettings = await settingsResponse.json();
      setThemes(themesData.themes || []);
      setSettings(settingsData);
      setSiteName(settingsData.siteName || '');
      setFooterText(settingsData.footerText || '');
      setSocialLinks(settingsData.socialLinks || []);
      setMainMenu(settingsData.menus?.main || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const flash = (message: string) => {
    setNotice(message);
    setTimeout(() => setNotice(''), 4000);
  };

  const handleActivate = async (name: string) => {
    setActivating(name);
    setError('');
    try {
      const response = await apiFetch('/api/themes/active', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name }),
      });
      if (!response.ok) {
        const issue = await parseApiErrorResponse(response, `HTTP ${response.status}`);
        throw new Error(
          issue.code === 'extension_incompatible' ? extensionIncompatible[locale] : issue.message
        );
      }
      const data = await response.json();
      setThemes(data.themes || []);
      flash(t('appearance.activated'));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setActivating('');
    }
  };

  const handleSaveSettings = async () => {
    setSaving(true);
    setError('');
    try {
      const response = await apiFetch('/api/settings/theme', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          siteName: siteName.trim() || undefined,
          footerText: footerText.trim() || undefined,
          socialLinks: socialLinks.filter((l) => l.label.trim() && l.url.trim()),
          menus: { main: mainMenu.filter((l) => l.label.trim() && l.url.trim()) },
        }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(body?.detail ? JSON.stringify(body.detail) : `HTTP ${response.status}`);
      }
      const data: ThemeSettings = await response.json();
      setSettings(data);
      flash(t('appearance.saved'));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  const updateLink = (
    list: LinkItem[],
    setList: (v: LinkItem[]) => void,
    index: number,
    patch: Partial<LinkItem>
  ) => {
    setList(list.map((item, i) => (i === index ? { ...item, ...patch } : item)));
  };

  const linkEditor = (list: LinkItem[], setList: (v: LinkItem[]) => void, addLabel: string) => (
    <div className="space-y-2">
      {list.map((item, index) => (
        <div key={index} className="flex items-center gap-2">
          <input
            type="text"
            value={item.label}
            onChange={(e) => updateLink(list, setList, index, { label: e.target.value })}
            placeholder={t('appearance.linkLabel')}
            aria-label={t('appearance.linkLabel')}
            className={`${inputClass} w-40`}
          />
          <input
            type="text"
            value={item.url}
            onChange={(e) => updateLink(list, setList, index, { url: e.target.value })}
            placeholder={t('appearance.linkUrl')}
            aria-label={t('appearance.linkUrl')}
            className={`${inputClass} flex-1`}
          />
          <button
            type="button"
            onClick={() => setList(list.filter((_, i) => i !== index))}
            aria-label={t('appearance.removeLink')}
            className="rounded-lg p-2 text-muted transition-colors hover:bg-surface-muted hover:text-foreground"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ))}
      <button
        type="button"
        onClick={() => setList([...list, { label: '', url: '' }])}
        className={`${btnSecondary} inline-flex items-center gap-1.5 text-sm`}
      >
        <Plus className="h-4 w-4" />
        {addLabel}
      </button>
    </div>
  );

  if (loading) {
    return (
      <div className="space-y-6">
        <h1 className={pageTitleClass}>{t('appearance.title')}</h1>
        <p className="text-muted">{t('common.loading')}</p>
      </div>
    );
  }

  const activeTheme = themes.find((theme) => theme.active);

  return (
    <div className="space-y-6">
      <div>
        <h1 className={pageTitleClass}>{t('appearance.title')}</h1>
        <p className={pageDescriptionClass}>{t('appearance.subtitle')}</p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-600 dark:text-red-400">
          {t('appearance.loadError')}: {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-600 dark:text-emerald-400">
          {notice}
        </div>
      )}

      {/* Active theme */}
      {activeTheme && (
        <div className={`${cardClass} p-6 bg-gradient-to-r from-primary/5 to-accent/5`}>
          <div className="text-sm text-muted mb-1">{t('appearance.activeTheme')}</div>
          <h2 className="text-2xl font-bold text-foreground">{activeTheme.name}</h2>
          {activeTheme.description && (
            <p className="text-foreground/80 mt-2">{activeTheme.description}</p>
          )}
          <p className="mt-2 text-xs text-muted/80">v{activeTheme.version}</p>
        </div>
      )}

      {/* Theme list */}
      <div>
        <h2 className="text-xl font-semibold text-foreground mb-4">
          {t('appearance.availableThemes')}
        </h2>
        {themes.length === 0 ? (
          <div className={`${cardClass} p-6 text-sm text-muted`}>{t('appearance.noThemes')}</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {themes.map((theme) => (
              <div
                key={theme.name}
                className={`${cardClass} p-4 transition-colors ${
                  theme.active ? 'border-primary ring-1 ring-ring' : 'hover:border-border-strong'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <h3 className="font-semibold text-foreground">{theme.name}</h3>
                  {theme.active && <span className={badgePrimary}>{t('common.active')}</span>}
                </div>
                {theme.description && (
                  <p className="text-sm text-muted mt-1">{theme.description}</p>
                )}
                <p className="mt-2 text-xs text-muted">
                  {t('contentTypeEdit.typeBlocks')} · {theme.pageBlocks?.join(', ') || '—'}
                </p>
                <p className="mt-2 text-xs text-muted">
                  {t('locales.title')} · <bdi>{theme.locales?.join(', ') || '—'}</bdi>
                </p>
                <p className="mt-2 break-words text-xs text-muted">
                  {t('appearance.reservedPaths')} ·{' '}
                  <bdi>{theme.reservedSlugs?.map((slug) => '/' + slug).join(', ') || '—'}</bdi>
                </p>
                <div className="mt-2 text-xs text-muted/80">v{theme.version}</div>
                <div className="mt-4">
                  {theme.active ? (
                    <span className="inline-flex items-center gap-1.5 text-sm text-muted">
                      <Check className="h-4 w-4 text-primary" />
                      {t('appearance.inUse')}
                    </span>
                  ) : (
                    <button
                      onClick={() => handleActivate(theme.name)}
                      disabled={activating === theme.name}
                      className={`${btnPrimary} text-sm py-2 disabled:opacity-50`}
                    >
                      {activating === theme.name
                        ? t('appearance.activating')
                        : t('appearance.activate')}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
        <p className="mt-3 text-xs text-muted/80">{t('appearance.themesLocation')}</p>
      </div>

      {/* Theme settings */}
      <div className={`${cardClass} p-6 space-y-5`}>
        <h2 className="text-xl font-semibold text-foreground">{t('appearance.settingsTitle')}</h2>

        <div>
          <label className={labelClass} htmlFor="appearance-site-name">
            {t('appearance.siteName')}
          </label>
          <input
            id="appearance-site-name"
            type="text"
            value={siteName}
            onChange={(e) => setSiteName(e.target.value)}
            className={inputClass}
            placeholder="MDHAPS"
          />
          <p className="mt-1 text-xs text-muted/80">{t('appearance.siteNameHelp')}</p>
        </div>

        <div>
          <label className={labelClass} htmlFor="appearance-footer-text">
            {t('appearance.footerText')}
          </label>
          <input
            id="appearance-footer-text"
            type="text"
            value={footerText}
            onChange={(e) => setFooterText(e.target.value)}
            className={inputClass}
          />
          <p className="mt-1 text-xs text-muted/80">{t('appearance.footerTextHelp')}</p>
        </div>

        <div>
          <div className={labelClass}>{t('appearance.mainMenu')}</div>
          <p className="mb-2 text-xs text-muted/80">{t('appearance.mainMenuHelp')}</p>
          {linkEditor(mainMenu, setMainMenu, t('appearance.addMenuItem'))}
        </div>

        <div>
          <div className={labelClass}>{t('appearance.socialLinks')}</div>
          <p className="mb-2 text-xs text-muted/80">{t('appearance.socialLinksHelp')}</p>
          {linkEditor(socialLinks, setSocialLinks, t('appearance.addSocialLink'))}
        </div>

        <div className="flex gap-2 pt-2">
          <button
            onClick={handleSaveSettings}
            disabled={saving}
            className={`${btnPrimary} disabled:opacity-50`}
          >
            {saving ? t('appearance.saving') : t('common.saveChanges')}
          </button>
        </div>
      </div>
    </div>
  );
}
