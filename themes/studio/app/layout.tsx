import { headers } from 'next/headers';
import type { ReactNode } from 'react';

import { StudioFrame } from './StudioFrame';
import { settings } from './api';
import { defaultLocale, isLocale, messages } from './i18n';
import { direction } from './routes';
import './studio.css';

export const dynamic = 'force-dynamic';

async function requestLocale() {
  const value = (await headers()).get('x-studio-locale');
  return isLocale(value) ? value : defaultLocale;
}

export async function generateMetadata() {
  const [site, locale] = await Promise.all([settings(), requestLocale()]);
  return { referrer: 'no-referrer', title: site.siteName + ' · ' + messages[locale].bureau };
}

export default async function Layout({ children }: { children: ReactNode }) {
  const [site, locale] = await Promise.all([settings(), requestLocale()]);
  return (
    <html lang={locale} dir={direction(locale)} suppressHydrationWarning>
      <body id="top">
        <StudioFrame site={site}>{children}</StudioFrame>
      </body>
    </html>
  );
}
