'use client';

import { createElement, useEffect } from 'react';

import { connectSiteAccent } from '../../../packages/appearance/site';

export function AccentPicker({ locale }: { locale: string }) {
  useEffect(connectSiteAccent, []);
  return createElement('mdhaps-accent', {
    lang: locale,
    style: { display: 'inline-block', width: 40, height: 40, flexShrink: 0 },
  });
}
