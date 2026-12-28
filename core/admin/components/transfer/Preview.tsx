'use client';

import { useEffect, useState } from 'react';

import Canvas from '@/components/visual/Canvas';
import { CanvasRichText, text } from '@/components/visual/CanvasFields';
import { visualLabels } from '@/components/visual/labels';
import { isObject, type FieldValues } from '@/lib/fieldValues';
import { useI18n } from '@/lib/i18n';
import { request } from './client';

type Theme = { theme: string; siteName: string };

function readOnly() {}

export default function Preview({ fields, page = false }: { fields: FieldValues; page?: boolean }) {
  const { t, locale } = useI18n();
  const [site, setSite] = useState<Theme>({ theme: 'default', siteName: '' });
  const labels = visualLabels[locale];
  const blocks = page && Array.isArray(fields.blocks) ? fields.blocks.filter(isObject) : [];
  const title = text(fields.title);
  const body = text(fields.body);

  useEffect(() => {
    if (!page) return;
    let ignore = false;
    void request<Theme>('settings/theme')
      .then((theme) => {
        if (!ignore) setSite(theme);
      })
      .catch(() => {
        // If the theme is unavailable, the standard page still shows the copy.
      });
    return () => {
      ignore = true;
    };
  }, [page]);

  if (!blocks.length)
    return (
      <article dir="auto" className="space-y-3 p-4 bg-surface-muted [overflow-wrap:anywhere]">
        <h3 className="font-semibold text-lg">{title}</h3>
        {text(fields.excerpt) && <p className="text-muted">{text(fields.excerpt)}</p>}
        <CanvasRichText value={body} label={t('content.preview')} path="body" />
      </article>
    );

  return (
    <Canvas
      preview
      blocks={blocks}
      title={title}
      body={body}
      active={-1}
      siteName={site.siteName}
      theme={site.theme}
      dir={/^[\s\d]*[\u0590-\u08ff]/.test(title) ? 'rtl' : 'ltr'}
      onSelect={readOnly}
      onEdit={readOnly}
      onMove={readOnly}
      labels={{
        hidden: labels.hidden,
        empty: labels.empty,
        move: labels.move,
        edit: t('common.edit'),
        unsupported: labels.unsupported,
      }}
    />
  );
}
