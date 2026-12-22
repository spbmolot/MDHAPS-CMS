'use client';

import { Check, CircleAlert, LoaderCircle, Monitor, Moon, Sun } from 'lucide-react';
import { useAccentProfile } from '@/lib/accent-profile';
import { useI18n } from '@/lib/i18n';
import { profileAccentLabels } from '@/lib/i18n/profileAccent';
import { useTheme } from '@/lib/theme';
import { AccentPicker } from './AccentPicker';
import { InterfaceLanguageSelect } from './InterfaceLanguageSelect';
import { btnSmSecondary, cardClass } from './ui';

export function ProfileAccent() {
  const { locale, t } = useI18n();
  const { color, status, retry, profile } = useAccentProfile();
  const { theme, setTheme } = useTheme();
  const labels = profileAccentLabels[locale];
  const pending = { icon: LoaderCircle, tone: 'text-muted', motion: 'motion-safe:animate-spin' };
  const state = {
    loading: { ...pending, message: t('common.loading') },
    saving: { ...pending, message: t('common.saving') },
    saved: { icon: Check, tone: 'text-success', message: labels.saved, motion: '' },
    guest: { icon: Monitor, tone: 'text-muted', message: labels.guest, motion: '' },
    error: { icon: CircleAlert, tone: 'text-danger', message: labels.error, motion: '' },
  }[status];

  return (
    <section
      className={`${cardClass} p-4 sm:p-6 [overflow-wrap:anywhere]`}
      aria-labelledby="profile-accent-title"
      data-testid="profile-accent"
    >
      <h2 id="profile-accent-title" className="text-lg font-semibold text-foreground">
        {labels.title}
      </h2>
      <p className="mt-1 text-sm leading-6 text-muted">{labels.hint}</p>
      <div className="mt-5 grid min-w-0 grid-cols-1 items-center gap-x-5 gap-y-2 text-sm font-medium sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] sm:gap-y-4">
        <span id="profile-theme-label">{labels.theme}</span>
        <div
          role="group"
          aria-labelledby="profile-theme-label"
          className="grid grid-cols-2 gap-1 rounded-xl border border-border bg-surface-muted p-1"
        >
          {(['light', 'dark'] as const).map((value) => {
            const Icon = value === 'light' ? Sun : Moon;
            return (
              <button
                key={value}
                type="button"
                data-testid={`profile-theme-${value}`}
                aria-pressed={theme === value}
                disabled={!profile}
                onClick={() => setTheme(value)}
                className={`flex min-h-9 items-center justify-center gap-1.5 rounded-lg px-2 py-1.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50 ${theme === value ? 'bg-surface text-primary shadow-sm' : 'text-muted hover:text-foreground'}`}
              >
                <Icon aria-hidden="true" size={16} className="shrink-0" />
                <span className="min-w-0">{labels[value]}</span>
              </button>
            );
          })}
        </div>
        <label htmlFor="profile-language" className="mt-2 sm:mt-0">
          {t('settings.interfaceLanguage')}
        </label>
        <InterfaceLanguageSelect id="profile-language" />
        <span className="mt-2 sm:mt-0">{labels.color}</span>
        <div className="flex items-center gap-3">
          <AccentPicker locale={locale} />
          <code
            dir="ltr"
            className="text-sm font-medium text-foreground"
            data-testid="profile-accent-value"
          >
            {color.toUpperCase()}
          </code>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-4">
        <span
          role="status"
          aria-atomic="true"
          data-testid="profile-accent-status"
          data-status={status}
          className={`inline-flex items-center gap-1.5 text-sm ${state.tone}`}
        >
          <state.icon size={16} aria-hidden="true" className={`shrink-0 ${state.motion}`} />
          {state.message}
        </span>
        {status === 'error' && (
          <button type="button" className={btnSmSecondary} onClick={retry}>
            {labels.retry}
          </button>
        )}
      </div>
    </section>
  );
}
