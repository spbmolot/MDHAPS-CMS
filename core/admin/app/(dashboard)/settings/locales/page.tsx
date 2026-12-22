'use client';

import { useEffect, useState } from 'react';
import { Globe, Plus } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useT } from '@/lib/i18n';
import {
  badgePrimary,
  badgeWarning,
  btnPrimary,
  btnSecondary,
  btnSmDanger,
  btnSmSecondary,
  btnSmSuccess,
  btnSmWarning,
  cardClass,
  inputClass,
  overlayClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

interface Locale {
  id: string;
  code: string;
  name: string;
  native_name: string;
  is_default: boolean;
  is_active: boolean;
  direction: string;
}

export default function LocalesPage() {
  const t = useT();
  const [locales, setLocales] = useState<Locale[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAddModal, setShowAddModal] = useState(false);
  const [newLocale, setNewLocale] = useState({
    code: '',
    name: '',
    native_name: '',
    direction: 'ltr',
  });
  const [saving, setSaving] = useState(false);

  const fetchLocales = async () => {
    try {
      const res = await apiFetch(`/api/i18n/locales?active_only=false`);
      if (res.ok) {
        const data = await res.json();
        setLocales(data);
      }
    } catch (err) {
      console.error('Failed to fetch locales:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLocales();
  }, []);

  const handleAddLocale = async () => {
    if (!newLocale.code || !newLocale.name) return;

    setSaving(true);
    try {
      const res = await apiFetch(`/api/i18n/locales`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(newLocale),
      });

      if (res.ok) {
        setShowAddModal(false);
        setNewLocale({ code: '', name: '', native_name: '', direction: 'ltr' });
        fetchLocales();
      } else {
        const data = await res.json();
        alert(data.detail || t('locales.addFailed'));
      }
    } catch (err) {
      alert(t('locales.addFailed'));
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (locale: Locale) => {
    try {
      const res = await apiFetch(`/api/i18n/locales/${locale.code}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ is_active: !locale.is_active }),
      });

      if (res.ok) {
        fetchLocales();
      }
    } catch (err) {
      console.error('Failed to toggle locale:', err);
    }
  };

  const handleSetDefault = async (locale: Locale) => {
    try {
      const res = await apiFetch(`/api/i18n/locales/${locale.code}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ is_default: true }),
      });

      if (res.ok) {
        fetchLocales();
      }
    } catch (err) {
      console.error('Failed to set default:', err);
    }
  };

  const handleDelete = async (locale: Locale) => {
    if (locale.is_default) {
      alert(t('locales.deleteDefaultError'));
      return;
    }

    if (!confirm(t('locales.confirmDelete', { name: locale.name }))) return;

    try {
      const res = await apiFetch(`/api/i18n/locales/${locale.code}`, {
        method: 'DELETE',
      });

      if (res.ok) {
        fetchLocales();
      }
    } catch (err) {
      console.error('Failed to delete locale:', err);
    }
  };

  const commonLocales = [
    { code: 'en', name: 'English', native_name: 'English' },
    { code: 'ru', name: 'Russian', native_name: 'Русский' },
    { code: 'de', name: 'German', native_name: 'Deutsch' },
    { code: 'fr', name: 'French', native_name: 'Français' },
    { code: 'es', name: 'Spanish', native_name: 'Español' },
    { code: 'zh', name: 'Chinese', native_name: '中文' },
    { code: 'ja', name: 'Japanese', native_name: '日本語' },
    { code: 'ko', name: 'Korean', native_name: '한국어' },
    { code: 'ar', name: 'Arabic', native_name: 'العربية' },
    { code: 'pt', name: 'Portuguese', native_name: 'Português' },
  ];

  return (
    <div>
      <div className="flex flex-col items-stretch gap-4 sm:flex-row sm:items-center sm:justify-between mb-8">
        <div>
          <h1 className={pageTitleClass}>{t('locales.title')}</h1>
          <p className={pageDescriptionClass}>{t('locales.subtitle')}</p>
        </div>
        <button onClick={() => setShowAddModal(true)} className={btnPrimary}>
          <Plus className="w-4 h-4" />
          {t('locales.addLanguage')}
        </button>
      </div>

      {loading ? (
        <div className="text-center py-12 text-muted">{t('locales.loading')}</div>
      ) : locales.length === 0 ? (
        <div className="text-center py-12">
          <Globe className="w-12 h-12 text-muted/40 mx-auto mb-4" />
          <p className="text-muted mb-4">{t('locales.empty')}</p>
          <button onClick={() => setShowAddModal(true)} className="text-primary hover:underline">
            {t('locales.emptyCta')}
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {locales.map((locale) => (
            <div
              key={locale.id}
              className={`${cardClass} p-6 ${
                locale.is_default ? 'border-primary/50 ring-1 ring-ring' : ''
              }`}
            >
              <div className="flex items-center justify-between flex-wrap gap-4">
                <div className="flex min-w-0 items-center gap-4">
                  {/* ISO code badge: flag emoji do not render on Windows */}
                  <div className="w-12 h-12 shrink-0 bg-primary/10 rounded-lg flex items-center justify-center">
                    <span className="text-primary font-bold text-sm uppercase tracking-wide">
                      {locale.code}
                    </span>
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-foreground">{locale.name}</span>
                      <span className="text-muted">({locale.native_name})</span>
                      <code className="text-xs bg-foreground/5 px-2 py-0.5 rounded-md text-muted font-mono">
                        {locale.code}
                      </code>
                      {locale.is_default && (
                        <span className={badgePrimary}>{t('locales.defaultBadge')}</span>
                      )}
                      {locale.direction === 'rtl' && <span className={badgeWarning}>RTL</span>}
                    </div>
                    <div className="text-sm text-muted mt-1">
                      {locale.is_active ? t('common.active') : t('common.inactive')}
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {!locale.is_default && (
                    <button onClick={() => handleSetDefault(locale)} className={btnSmSecondary}>
                      {t('locales.setDefault')}
                    </button>
                  )}
                  <button
                    onClick={() => handleToggleActive(locale)}
                    className={locale.is_active ? btnSmWarning : btnSmSuccess}
                  >
                    {locale.is_active ? t('locales.deactivate') : t('locales.activate')}
                  </button>
                  {!locale.is_default && (
                    <button onClick={() => handleDelete(locale)} className={btnSmDanger}>
                      {t('common.delete')}
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Add Locale Modal */}
      {showAddModal && (
        <div className={overlayClass}>
          <div className={`${cardClass} shadow-pop p-6 w-full max-w-md`}>
            <h2 className="text-xl font-bold text-foreground mb-4">{t('locales.addLanguage')}</h2>

            <div className="space-y-4">
              <div>
                <label className="block text-sm text-foreground/80 mb-2">
                  {t('locales.quickPick')}
                </label>
                <div className="flex flex-wrap gap-2">
                  {commonLocales
                    .filter((cl) => !locales.some((l) => l.code === cl.code))
                    .slice(0, 6)
                    .map((cl) => (
                      <button
                        key={cl.code}
                        onClick={() =>
                          setNewLocale({
                            code: cl.code,
                            name: cl.name,
                            native_name: cl.native_name,
                            direction: cl.code === 'ar' ? 'rtl' : 'ltr',
                          })
                        }
                        className={btnSmSecondary}
                      >
                        {cl.native_name}
                      </button>
                    ))}
                </div>
              </div>

              <div>
                <label className="block text-sm text-foreground/80 mb-2">
                  {t('locales.codeLabel')}
                </label>
                <input
                  type="text"
                  value={newLocale.code}
                  onChange={(e) =>
                    setNewLocale({ ...newLocale, code: e.target.value.toLowerCase() })
                  }
                  className={inputClass}
                  placeholder={t('locales.codePlaceholder')}
                  maxLength={5}
                />
              </div>

              <div>
                <label className="block text-sm text-foreground/80 mb-2">
                  {t('locales.nameLabel')}
                </label>
                <input
                  type="text"
                  value={newLocale.name}
                  onChange={(e) => setNewLocale({ ...newLocale, name: e.target.value })}
                  className={inputClass}
                  placeholder={t('locales.namePlaceholder')}
                />
              </div>

              <div>
                <label className="block text-sm text-foreground/80 mb-2">
                  {t('locales.nativeNameLabel')}
                </label>
                <input
                  type="text"
                  value={newLocale.native_name}
                  onChange={(e) => setNewLocale({ ...newLocale, native_name: e.target.value })}
                  className={inputClass}
                  placeholder={t('locales.nativeNamePlaceholder')}
                />
              </div>

              <div>
                <label className="block text-sm text-foreground/80 mb-2">
                  {t('locales.directionLabel')}
                </label>
                <select
                  value={newLocale.direction}
                  onChange={(e) => setNewLocale({ ...newLocale, direction: e.target.value })}
                  className={inputClass}
                  aria-label={t('locales.directionAria')}
                >
                  <option value="ltr">{t('locales.ltr')}</option>
                  <option value="rtl">{t('locales.rtl')}</option>
                </select>
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 mt-6">
              <button onClick={() => setShowAddModal(false)} className={btnSecondary}>
                {t('common.cancel')}
              </button>
              <button
                onClick={handleAddLocale}
                disabled={saving || !newLocale.code || !newLocale.name}
                className={btnPrimary}
              >
                {saving ? t('common.saving') : t('common.add')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
