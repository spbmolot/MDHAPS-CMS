'use client';

import { usePageView } from '@mdhaps/forms/analytics';
import { usePathname } from 'next/navigation';
import type { Locale } from '@/lib/i18n/config';

export function PageView({ locale }: { locale: Locale }) {
  usePageView(usePathname(), locale);
  return null;
}
