import type { ReactNode } from 'react';
import { Link2, Settings2 } from 'lucide-react';
import { useT } from '@/lib/i18n';
import { useAccess } from '@/lib/access';
import { SLUG_INPUT_PATTERN, SLUG_MAX_LENGTH, isValidSlug } from '@/lib/slug';
import SchedulingFields from '@/components/SchedulingFields';
import { ReservedSlug } from '@/components/SectionLibrary';
import { cardClass, inputSmClass, labelClass } from '@/components/ui';

export const editorGrid = 'grid min-w-0 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_20rem]';
export const editorPanel = cardClass + ' min-w-0 space-y-5 p-4 sm:p-6';
export const editorHeading =
  'flex items-center gap-2 border-b border-border pb-4 text-base font-semibold text-foreground';
export const editorActions = 'flex flex-wrap items-center justify-end gap-2 sm:gap-3';

type Status = 'draft' | 'published';

interface ContentSettingsProps {
  children?: ReactNode;
  independent?: boolean;
  contentType: string;
  originalSlug?: string;
  slug: string;
  onSlugChange: (value: string) => void;
  status: Status;
  onStatusChange: (status: Status) => void;
  publishAt: string;
  unpublishAt: string;
  onPublishAtChange: (value: string) => void;
  onUnpublishAtChange: (value: string) => void;
}

export default function ContentSettings({
  children,
  independent,
  contentType,
  originalSlug,
  slug,
  onSlugChange,
  status,
  onStatusChange,
  publishAt,
  unpublishAt,
  onPublishAtChange,
  onUnpublishAtChange,
}: ContentSettingsProps) {
  const t = useT();
  const { can } = useAccess();
  const canPublish = can('content:publish') && !independent;
  const invalid = slug !== originalSlug && !!slug && !isValidSlug(slug);
  return (
    <aside className="min-w-0 space-y-5">
      <section className={cardClass + ' min-w-0 space-y-4 p-4 sm:p-5'}>
        <h2 className={editorHeading}>
          <Settings2 size={18} className="text-primary" aria-hidden />
          {t('nav.settings')}
        </h2>
        {children}
        <div>
          <label htmlFor="slug" className={labelClass}>
            {t('contentForm.slug')}
          </label>
          <div className="relative" dir="ltr">
            <Link2
              size={16}
              aria-hidden
              className="pointer-events-none absolute start-3 top-1/2 -translate-y-1/2 text-muted"
            />
            <input
              id="slug"
              type="text"
              required
              value={slug}
              onChange={(e) => onSlugChange(e.target.value)}
              className={inputSmClass + ' !ps-9'}
              placeholder="url-friendly-slug"
              pattern={slug === originalSlug ? undefined : SLUG_INPUT_PATTERN}
              maxLength={SLUG_MAX_LENGTH}
              title={t('contentForm.slugHelp')}
              aria-describedby={invalid ? 'slug-invalid' : 'slug-help'}
              aria-invalid={invalid || undefined}
            />
          </div>
          {invalid ? (
            <p id="slug-invalid" className="mt-1.5 text-xs leading-relaxed text-danger">
              {t('contentForm.slugInvalid')}
            </p>
          ) : (
            <p id="slug-help" className="mt-1.5 text-xs leading-relaxed text-muted">
              {t('contentForm.slugHelp')}
            </p>
          )}
          {contentType === 'page' && <ReservedSlug slug={slug} />}
        </div>
        {canPublish && (
          <div>
            <label htmlFor="status" className={labelClass}>
              {t('contentForm.status')}
            </label>
            <div className="relative">
              <span
                aria-hidden
                className={`pointer-events-none absolute start-3.5 top-1/2 h-2 w-2 -translate-y-1/2 rounded-full ${status === 'draft' ? 'bg-warning' : 'bg-success'}`}
              />
              <select
                id="status"
                value={status}
                onChange={(e) => onStatusChange(e.target.value as Status)}
                className={inputSmClass + ' !ps-8'}
              >
                <option value="draft">{t('common.draft')}</option>
                <option value="published">{t('common.published')}</option>
              </select>
            </div>
          </div>
        )}
      </section>
      {canPublish && (
        <SchedulingFields
          publishAt={publishAt}
          unpublishAt={unpublishAt}
          onPublishAtChange={onPublishAtChange}
          onUnpublishAtChange={onUnpublishAtChange}
          status={status}
        />
      )}
    </aside>
  );
}
