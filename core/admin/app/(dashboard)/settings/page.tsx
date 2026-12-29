'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Boxes,
  KeyRound,
  Languages,
  ScrollText,
  Webhook,
  ChevronRight,
  Save,
  Check,
  SlidersHorizontal,
  Globe2,
  Files,
} from 'lucide-react';
import { InterfaceLanguageSelect } from '@/components/InterfaceLanguageSelect';
import SiteOperations from '@/components/SiteOperations';
import { EditorialPolicy } from '@/components/EditorialPolicy';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import { useT } from '@/lib/i18n';
import {
  alertError,
  btnPrimary,
  cardTitleClass,
  cardClass,
  helpTextClass,
  inputClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
  spinnerClass,
} from '@/components/ui';

interface SiteSettings {
  siteName: string;
  siteDescription: string;
  siteUrl: string;
  adminEmail: string;
  language: string;
  timezone: string;
  postsPerPage: number;
  commentsEnabled: boolean;
  registrationEnabled: boolean;
}

/** iOS-style switch. The knob uses the primary-foreground token (white in both themes). */
function Toggle({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
}) {
  return (
    <label className="relative inline-flex shrink-0 items-center cursor-pointer">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        aria-label={label}
        className="sr-only peer"
      />
      <div className="w-11 h-6 bg-foreground/15 peer-focus:outline-none peer-focus:ring-2 peer-focus:ring-ring rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-primary-foreground after:rounded-full after:h-5 after:w-5 after:transition-all after:shadow-sm peer-checked:bg-primary transition-colors"></div>
    </label>
  );
}

export default function SettingsPage() {
  const { can, canVisit } = useAccess();
  const manageSettings = can('settings:manage');
  const t = useT();
  const [settings, setSettings] = useState<SiteSettings>({
    siteName: 'MDHAPS CMS',
    siteDescription: 'Modern Headless CMS',
    siteUrl: 'https://example.com',
    adminEmail: 'admin@example.com',
    language: 'en',
    timezone: 'UTC',
    postsPerPage: 10,
    commentsEnabled: true,
    registrationEnabled: false,
  });
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!manageSettings) {
      setLoading(false);
      return;
    }
    const load = async () => {
      try {
        const res = await apiFetch(`/api/admin/settings`);
        if (res.ok) {
          const data = await res.json();
          setSettings(data);
        }
      } catch (err) {
        console.error('Failed to load settings:', err);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [manageSettings]);

  const handleSave = async () => {
    try {
      const res = await apiFetch(`/api/admin/settings`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(settings),
      });
      if (res.ok) {
        setError(null);
        setSaved(true);
        setTimeout(() => setSaved(false), 3000);
      } else {
        const data = await res.json().catch(() => ({}));
        const detail = Array.isArray(data.detail)
          ? data.detail
              .map((d: { loc?: string[]; msg: string }) => `${d.loc?.at(-1)}: ${d.msg}`)
              .join('; ')
          : data.detail;
        setError(detail || t('settings.saveError'));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t('settings.saveError'));
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className={spinnerClass}></div>
      </div>
    );
  }

  return (
    <div className="space-y-5 sm:space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className={pageTitleClass}>{t('settings.title')}</h1>
          <p className={pageDescriptionClass}>{t('settings.subtitle')}</p>
        </div>
        {manageSettings && (
          <button onClick={handleSave} className={`${btnPrimary} w-full sm:w-auto`}>
            {saved ? (
              <Check aria-hidden="true" className="size-4" />
            ) : (
              <Save aria-hidden="true" className="size-4" />
            )}
            {saved ? t('settings.saved') : t('common.saveChanges')}
          </button>
        )}
      </div>

      {error && (
        <div role="alert" className={alertError}>
          {error}
        </div>
      )}

      <div
        className={`grid items-start gap-5 sm:gap-6 ${manageSettings ? 'xl:grid-cols-[minmax(0,1fr)_minmax(300px,36%)]' : 'max-w-2xl'}`}
      >
        <aside
          className={`space-y-5 sm:space-y-6 min-w-0 ${manageSettings ? 'xl:col-start-2 xl:row-start-1' : ''}`}
        >
          {' '}
          <div className={`${cardClass} divide-y divide-border overflow-hidden empty:hidden`}>
            {[
              {
                href: '/settings/content-types',
                Icon: Boxes,
                title: t('contentTypes.title'),
                detail: t('contentTypes.subtitle'),
              },
              {
                href: '/settings/locales',
                Icon: Languages,
                title: t('locales.title'),
                detail: t('locales.subtitle'),
              },
              {
                href: '/settings/webhooks',
                Icon: Webhook,
                title: t('webhooks.title'),
                detail: t('webhooks.subtitle'),
              },
              {
                href: '/settings/api-keys',
                Icon: KeyRound,
                title: t('settings.apiKeys'),
                detail: t('settings.apiKeysHelp'),
              },
              {
                href: '/settings/audit-log',
                Icon: ScrollText,
                title: t('auditLog.title'),
                detail: t('auditLog.subtitle'),
              },
            ]
              .filter((link) => canVisit(link.href))
              .map(({ href, Icon, title, detail }) => (
                <Link
                  href={href}
                  key={href}
                  className="group flex items-center gap-3 p-4 sm:p-5 transition-colors hover:bg-primary/5 focus-visible:bg-primary/5"
                >
                  <span className="inline-flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                    <Icon aria-hidden="true" className="size-5" />
                  </span>
                  <div className="grow min-w-0 [overflow-wrap:anywhere]">
                    <h2 className="font-semibold text-foreground">{title}</h2>
                    <p className="text-xs leading-5 text-muted mt-1">{detail}</p>
                  </div>
                  <ChevronRight
                    aria-hidden="true"
                    className="size-4 shrink-0 text-muted group-hover:text-primary rtl:rotate-180"
                  />
                </Link>
              ))}
          </div>
          {/* Interface language — the hard, explicit choice of the admin panel
            language. Unlike the site settings above it is device-local:
            stored in localStorage and applied instantly, with no need to
            press Save. */}
          <div className={`${cardClass} p-4 sm:p-6`}>
            <h2 className={`${cardTitleClass} mb-5 flex items-center gap-2.5`}>
              <Languages aria-hidden="true" className="size-5 shrink-0 text-primary" />
              {t('settings.interfaceLanguage')}
            </h2>
            <div>
              <InterfaceLanguageSelect id="interface-language" />
              <p className={helpTextClass}>{t('settings.interfaceLanguageHelp')}</p>
            </div>
          </div>
        </aside>
        {manageSettings && (
          <div className="min-w-0 space-y-5 sm:space-y-6 xl:col-start-1 xl:row-start-1">
            <EditorialPolicy />
            {/* General Settings */}

            <div className={`${cardClass} p-4 sm:p-6`}>
              <h2 className={`${cardTitleClass} mb-5 flex items-center gap-2.5`}>
                <SlidersHorizontal aria-hidden="true" className="size-5 shrink-0 text-primary" />
                {t('settings.general')}
              </h2>
              <div className="space-y-4">
                <div>
                  <label htmlFor="setting-siteName" className={labelClass}>
                    {t('settings.siteName')}
                  </label>
                  <input
                    id="setting-siteName"
                    type="text"
                    value={settings.siteName}
                    onChange={(e) => setSettings({ ...settings, siteName: e.target.value })}
                    className={inputClass}
                  />
                </div>

                <div>
                  <label htmlFor="setting-siteDescription" className={labelClass}>
                    {t('settings.siteDescription')}
                  </label>
                  <textarea
                    id="setting-siteDescription"
                    value={settings.siteDescription}
                    onChange={(e) => setSettings({ ...settings, siteDescription: e.target.value })}
                    rows={3}
                    className={inputClass}
                  />
                </div>

                <div>
                  <label htmlFor="setting-siteUrl" className={labelClass}>
                    {t('settings.siteUrl')}
                  </label>
                  <input
                    id="setting-siteUrl"
                    type="url"
                    value={settings.siteUrl}
                    onChange={(e) => setSettings({ ...settings, siteUrl: e.target.value })}
                    className={inputClass}
                  />
                  <p className={helpTextClass}>{t('settings.siteUrlHelp')}</p>
                </div>

                <div>
                  <label htmlFor="setting-adminEmail" className={labelClass}>
                    {t('settings.adminEmail')}
                  </label>
                  <input
                    id="setting-adminEmail"
                    type="email"
                    value={settings.adminEmail}
                    onChange={(e) => setSettings({ ...settings, adminEmail: e.target.value })}
                    className={inputClass}
                  />
                </div>
              </div>
            </div>

            {/* Localization */}

            <div className={`${cardClass} p-4 sm:p-6`}>
              <h2 className={`${cardTitleClass} mb-5 flex items-center gap-2.5`}>
                <Globe2 aria-hidden="true" className="size-5 shrink-0 text-primary" />
                {t('settings.localization')}
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 [&>*]:min-w-0">
                <div>
                  <label htmlFor="setting-language" className={labelClass}>
                    {t('settings.language')}
                  </label>
                  <select
                    id="setting-language"
                    value={settings.language}
                    onChange={(e) => setSettings({ ...settings, language: e.target.value })}
                    className={inputClass}
                  >
                    <option value="en">English</option>
                    <option value="ru">Russian</option>
                    <option value="es">Spanish</option>
                    <option value="fr">French</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="setting-timezone" className={labelClass}>
                    {t('settings.timezone')}
                  </label>
                  <select
                    id="setting-timezone"
                    value={settings.timezone}
                    onChange={(e) => setSettings({ ...settings, timezone: e.target.value })}
                    className={inputClass}
                  >
                    <option value="UTC">UTC</option>
                    <option value="America/New_York">Eastern Time</option>
                    <option value="Europe/London">London</option>
                    <option value="Europe/Moscow">Moscow</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Content Settings */}
            <div className={`${cardClass} p-4 sm:p-6`}>
              <h2 className={`${cardTitleClass} mb-5 flex items-center gap-2.5`}>
                <Files aria-hidden="true" className="size-5 shrink-0 text-primary" />
                {t('settings.contentSection')}
              </h2>
              <div className="space-y-4">
                <div className="sm:max-w-xs">
                  <label htmlFor="setting-postsPerPage" className={labelClass}>
                    {t('settings.postsPerPage')}
                  </label>
                  <input
                    id="setting-postsPerPage"
                    type="number"
                    value={settings.postsPerPage}
                    onChange={(e) =>
                      setSettings({ ...settings, postsPerPage: parseInt(e.target.value) })
                    }
                    min={1}
                    max={100}
                    className={inputClass}
                  />
                </div>

                <div className="flex items-center justify-between gap-5 py-3 border-b border-border/60">
                  <div>
                    <div className="font-medium text-foreground">
                      {t('settings.enableComments')}
                    </div>
                    <div className="text-sm text-muted">{t('settings.enableCommentsHelp')}</div>
                  </div>
                  <Toggle
                    checked={settings.commentsEnabled}
                    onChange={(v) => setSettings({ ...settings, commentsEnabled: v })}
                    label={t('settings.enableComments')}
                  />
                </div>

                <div className="flex items-center justify-between gap-5 py-3">
                  <div>
                    <div className="font-medium text-foreground">
                      {t('settings.enableRegistration')}
                    </div>
                    <div className="text-sm text-muted">{t('settings.enableRegistrationHelp')}</div>
                  </div>
                  <Toggle
                    checked={settings.registrationEnabled}
                    onChange={(v) => setSettings({ ...settings, registrationEnabled: v })}
                    label={t('settings.enableRegistration')}
                  />
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
      {(manageSettings || can('operations:read')) && <SiteOperations />}
    </div>
  );
}
