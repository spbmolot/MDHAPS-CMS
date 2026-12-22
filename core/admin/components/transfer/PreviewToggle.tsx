'use client';

import dynamic from 'next/dynamic';
import { useState } from 'react';
import type { FieldValues } from '@/lib/fieldValues';
import { useI18n } from '@/lib/i18n';

const Preview = dynamic(() => import('./Preview'), { ssr: false });

export function PreviewToggle({ fields, page }: { fields: FieldValues; page?: boolean }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  return (
    <details className="mt-2 text-sm" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer text-primary">{t('content.preview')}</summary>
      {open && (
        <div
          data-testid="transfer-preview"
          className="mt-3 max-h-[65vh] rounded-xl overflow-auto border border-border"
        >
          <Preview fields={fields} page={page} />
        </div>
      )}
    </details>
  );
}
