import type { LocaleCode } from '@/lib/i18n';
import { labels } from './labels';
import { api } from './types';

// Check when the editor acts, not when the content list was loaded.
export async function catalogWarning(contentId: string, locale: LocaleCode) {
  const text = labels[locale];
  try {
    const { affected } = await api<{ affected: number }>(
      '/api/forms/catalog-impact?content_id=' + encodeURIComponent(contentId)
    );
    return affected
      ? text.lastChoice + ' · ' + affected.toLocaleString(locale) + '\n' + text.proceed
      : '';
  } catch {
    return text.impactUnavailable + '\n' + text.proceed;
  }
}
