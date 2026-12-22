'use client';

import { useAccentProfile } from '@/lib/accent-profile';
import { isSupportedLocale, LOCALE_NAMES, LOCALE_ORDER, useI18n } from '@/lib/i18n';
import { inputClass } from './ui';

export function InterfaceLanguageSelect({ id }: { id: string }) {
  const { locale, setLocale, t } = useI18n();
  const { profile, locale: preferred } = useAccentProfile();
  return (
    <select
      id={id}
      data-testid={id}
      aria-label={t('settings.interfaceLanguage')}
      disabled={!profile}
      value={preferred ?? ''}
      onChange={(event) => {
        const code = event.target.value;
        if (isSupportedLocale(code)) setLocale(code);
      }}
      className={inputClass}
    >
      {/* An inherited language must also be selectable as an explicit preference. */}
      {!preferred && (
        <option value="" hidden disabled>
          {LOCALE_NAMES[locale]}
        </option>
      )}
      {LOCALE_ORDER.map((code) => (
        <option key={code} value={code} lang={code}>
          {LOCALE_NAMES[code]}
        </option>
      ))}
    </select>
  );
}
