'use client';

import { createElement } from 'react';

import '../../../packages/appearance/accent.js';

export function AccentPicker({ locale }: { locale: string }) {
  return createElement('mdhaps-accent', {
    lang: locale,
    style: { display: 'inline-block', width: 40, height: 40, flexShrink: 0 },
  });
}
