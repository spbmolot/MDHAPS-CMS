'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, Languages, X } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { takeChangedSource } from '@/lib/translationUpdates';
import { alertWarning } from '@/components/ui';
import { centerLabels } from './labels';
import { needsReview } from './model';
import { useCenter } from './useCenter';

// A save in the standard form redirects to Content. A release from the
// editorial workspace stays on the same screen and supplies the ID directly.
export default function TranslationAlert({ publishedId }: { publishedId?: string }) {
  const { locale, t } = useI18n();
  const l = centerLabels[locale];
  const [id, setId] = useState(publishedId);
  useEffect(() => {
    const changed = publishedId || takeChangedSource();
    if (changed) setId(changed);
  }, [publishedId]);
  const query = id ? 'content_id=' + encodeURIComponent(id) : null;
  const { data, failed } = useCenter(query);
  const entry = data?.items[0];
  const targets = entry && data ? needsReview(entry, data.locales) : [];
  useEffect(() => {
    if (data && !targets.length) setId(undefined);
  }, [data, targets.length]);

  if (!id || (!failed && (!entry || !targets.length))) return null;
  return (
    <div
      role="status"
      data-testid="translation-alert"
      className={alertWarning + ' flex items-start gap-3'}
    >
      <Languages size={19} className="mt-0.5 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">
        {failed ? (
          l.error
        ) : (
          <>
            <p className="font-medium">{l.notice}</p>
            <div className="mt-1 flex flex-wrap gap-x-2 gap-y-1 break-words">
              <bdi className="max-w-full">{entry?.title || entry?.slug}</bdi>
              <span aria-hidden>·</span>
              {targets.map((x) => (
                <bdi key={x.code} className="font-semibold" lang={x.code}>
                  {x.native_name || x.name}
                </bdi>
              ))}
            </div>
          </>
        )}
        <Link
          href={'/translations?' + query}
          className="mt-2 inline-flex items-center gap-1 font-semibold hover:underline"
        >
          {l.compare} <ArrowRight size={15} className="rtl:rotate-180" aria-hidden />
        </Link>
      </div>
      <button
        type="button"
        className="rounded-lg p-1 hover:bg-warning/10"
        onClick={() => setId(undefined)}
        aria-label={t('common.close')}
      >
        <X size={16} aria-hidden />
      </button>
    </div>
  );
}
