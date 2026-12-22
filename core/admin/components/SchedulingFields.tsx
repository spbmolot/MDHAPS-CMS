'use client';

import { CalendarClock } from 'lucide-react';
import { useT } from '@/lib/i18n';
import { isScheduleRangeValid } from '@/lib/scheduling';
import { btnSmSecondary, cardClass, inputSmClass, labelClass } from '@/components/ui';

interface SchedulingFieldsProps {
  publishAt: string;
  unpublishAt: string;
  onPublishAtChange: (value: string) => void;
  onUnpublishAtChange: (value: string) => void;
  status?: 'draft' | 'published';
}

export default function SchedulingFields({
  publishAt,
  unpublishAt,
  onPublishAtChange,
  onUnpublishAtChange,
  status,
}: SchedulingFieldsProps) {
  const t = useT();
  const rangeInvalid = !isScheduleRangeValid(publishAt, unpublishAt);
  const publishAtTime = publishAt ? new Date(publishAt).getTime() : Number.NaN;
  const publishAtPending = !Number.isNaN(publishAtTime) && publishAtTime > Date.now();

  const clearSchedule = () => {
    onPublishAtChange('');
    onUnpublishAtChange('');
  };

  return (
    <section className={cardClass + ' min-w-0 p-4 sm:p-5'}>
      <fieldset className="min-w-0">
        <legend className="mb-2 flex w-full items-center gap-2 border-b border-border pb-4 text-base font-semibold text-foreground">
          <CalendarClock aria-hidden size={18} className="shrink-0 text-primary" />
          {t('scheduling.title')}
        </legend>
        <p className="mt-1 text-xs leading-relaxed text-muted">{t('scheduling.manualHint')}</p>

        <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-1">
          <div className="min-w-0">
            <label htmlFor="publish-at" className={labelClass}>
              {t('scheduling.publishAt')}
            </label>
            <input
              id="publish-at"
              type="datetime-local"
              step={1}
              value={publishAt}
              onChange={(e) => onPublishAtChange(e.target.value)}
              className={inputSmClass + ' min-w-0 max-w-full'}
              aria-describedby="publish-at-help"
            />
            <p id="publish-at-help" className="mt-1.5 text-xs leading-relaxed text-muted">
              {t('scheduling.publishAtHelp')}
            </p>
          </div>

          <div className="min-w-0">
            <label htmlFor="unpublish-at" className={labelClass}>
              {t('scheduling.unpublishAt')}
            </label>
            <input
              id="unpublish-at"
              type="datetime-local"
              step={1}
              value={unpublishAt}
              onChange={(e) => onUnpublishAtChange(e.target.value)}
              className={inputSmClass + ' min-w-0 max-w-full'}
              aria-describedby="unpublish-at-help"
            />
            <p id="unpublish-at-help" className="mt-1.5 text-xs leading-relaxed text-muted">
              {t('scheduling.unpublishAtHelp')}
            </p>
          </div>
        </div>

        {rangeInvalid && <p className="mt-3 text-sm text-danger">{t('scheduling.invalidRange')}</p>}

        {status === 'published' && publishAtPending && (
          <p className="mt-3 text-sm text-warning">{t('scheduling.publishedPublishAtHint')}</p>
        )}

        {(publishAt || unpublishAt) && (
          <button type="button" onClick={clearSchedule} className={`mt-4 ${btnSmSecondary}`}>
            {t('scheduling.clearSchedule')}
          </button>
        )}
      </fieldset>
    </section>
  );
}
