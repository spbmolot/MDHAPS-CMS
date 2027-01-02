'use client';

import { createElement } from 'react';
import { usePreferencesReady } from '@/lib/accent-profile';
import type { LocaleCode } from '@/lib/i18n';
import { profileAccentLabels } from '@/lib/i18n/profileAccent';

import '../../../packages/appearance/accent.js';

export function AccentPicker({ locale }: { locale: LocaleCode }) {
  const ready = usePreferencesReady();
  // The web component owns a shadow button and a popover. A disabled
  // attribute on its host would still allow a guest color to be selected.
  if (!ready) {
    return (
      <button
        type="button"
        disabled
        aria-label={profileAccentLabels[locale].color}
        className="grid size-10 shrink-0 cursor-not-allowed place-items-center opacity-50"
      >
        <span className="size-6 rounded-full border-4 border-surface bg-primary ring-2 ring-border" />
      </button>
    );
  }
  return createElement('mdhaps-accent', {
    lang: locale,
    style: { display: 'inline-block', width: 40, height: 40, flexShrink: 0 },
  });
}
