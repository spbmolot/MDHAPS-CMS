'use client';

import Link from 'next/link';
import { useMemo, useState } from 'react';
import { ArrowLeft, ChevronDown, ExternalLink, Layers3, Palette, Plus } from 'lucide-react';

import type { GlobalStyles } from '../../../../packages/visual/global';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import type { FieldDefinition } from '@/lib/contentTypes';
import type { FieldValues } from '@/lib/fieldValues';
import { useI18n, type LocaleCode } from '@/lib/i18n';
import { btnSm, btnSmSecondary, inputSmClass } from '@/components/ui';

import { compatible } from './LibraryTemplates';
import LibraryPreview from './LibraryPreview';
import { draftPayload, siteIds, siteKit, validKitAddresses, type SiteKit } from './LibraryKits';
import { libraryLabels } from './LibraryLabels';
import { kitLabels } from './LibraryKitLabels';

type Props = {
  field: FieldDefinition;
  language: LocaleCode;
  supported?: string[];
  length: number;
  onInsert: (blocks: FieldValues[]) => void;
  onStylePreview?: (styles: GlobalStyles) => void;
};

const action = btnSm + ' bg-primary text-primary-foreground hover:bg-primary-hover';
const row =
  'flex w-full min-w-0 items-center gap-2 rounded-xl border border-border bg-surface p-2 text-start hover:border-primary focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-60';

function Swatches({ kit }: { kit: SiteKit }) {
  const { accent, color, background } = kit.styles;
  return (
    <span aria-hidden className="inline-flex shrink-0 gap-1">
      {[background, accent, color].map((c) => (
        <span
          key={c}
          className="size-3 rounded-full border border-border"
          style={{ backgroundColor: c }}
        />
      ))}
    </span>
  );
}

export default function LibraryKitPicker(props: Props) {
  const { locale } = useI18n();
  const kits = useMemo(() => siteIds.map((id) => siteKit(id, props.language)), [props.language]);
  const [active, setActive] = useState<SiteKit | null>(null);
  return (
    <details
      data-testid="visual-kits"
      className="group rounded-xl border border-border bg-surface-muted/40 p-2.5"
    >
      <summary className="flex cursor-pointer list-none items-center gap-2 text-sm font-semibold [&::-webkit-details-marker]:hidden">
        <Layers3 size={16} className="shrink-0 text-primary" aria-hidden />
        {kitLabels[locale].title}
        <span className="text-xs text-muted">{kits.length.toLocaleString(locale)}</span>
        <ChevronDown size={15} className="ms-auto shrink-0 group-open:rotate-180" aria-hidden />
      </summary>
      {active ? (
        <Kit {...props} kit={active} back={() => setActive(null)} />
      ) : (
        <div className="mt-3 space-y-2">
          {kits.map((kit) => (
            <button
              key={kit.id}
              type="button"
              data-testid={'visual-kit-' + kit.id}
              className={row}
              onClick={() => setActive(kit)}
            >
              <LibraryPreview blocks={kit.pages[0].blocks} />
              <span className="min-w-0 flex-1">
                <span className="flex flex-wrap items-center justify-between gap-1 text-sm font-semibold">
                  <bdi>{kit.name}</bdi>
                  <Swatches kit={kit} />
                </span>
                <bdi lang={props.language} className="block text-xs text-muted">
                  {kit.sector}
                </bdi>
              </span>
            </button>
          ))}
        </div>
      )}
    </details>
  );
}

function Kit({
  kit,
  back,
  field,
  supported,
  length,
  onInsert,
  onStylePreview,
  language,
}: Props & { kit: SiteKit; back: () => void }) {
  const { locale, t } = useI18n();
  const { canCreate, can } = useAccess();
  const l = kitLabels[locale];
  const labels = libraryLabels[locale];
  const [stage, setStage] = useState<'browse' | 'addresses' | 'pending' | 'done'>('browse');
  const [slugs, setSlugs] = useState(() => kit.pages.map((page) => page.slug));
  const [conflicts, setConflicts] = useState<string[]>([]);
  const [error, setError] = useState('');
  const compatiblePages = kit.pages.map((page) => compatible(field, page.blocks, supported));
  const pending = stage === 'pending';
  const valid = validKitAddresses(slugs);
  const ready = canCreate && compatiblePages.every(Boolean);
  async function createDrafts() {
    if (stage !== 'addresses' || !ready || !valid || conflicts.length) return;
    setStage('pending');
    setError('');
    try {
      const response = await apiFetch('/api/content/page/batch-drafts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(draftPayload(kit, slugs)),
      });
      const data = await response.json();
      if (response.status === 409 && Array.isArray(data?.detail?.slugs)) {
        setConflicts(slugs.filter((slug) => data.detail.slugs.includes(slug)));
        setError(l.conflict);
      } else if (response.status === 403) setError(l.permission);
      else if (response.status === 422 || response.status === 409) setError(labels.mismatch);
      else if (
        response.status === 201 &&
        Array.isArray(data?.items) &&
        data.items.length === slugs.length &&
        slugs.every((slug, i) => data.items[i]?.slug === slug && data.items[i]?.status === 'draft')
      ) {
        setStage('done');
        return;
      } else setError(l.failed);
    } catch {
      setError(l.failed);
    }
    setStage('addresses');
  }
  return (
    <div className="mt-3 space-y-3">
      <button
        type="button"
        className="flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
        disabled={pending}
        onClick={back}
      >
        <ArrowLeft size={14} className="rtl:rotate-180" aria-hidden />
        {l.back}
      </button>
      <h4 className="flex flex-wrap items-center justify-between gap-1 text-sm font-semibold">
        <bdi>{kit.name}</bdi>
        <Swatches kit={kit} />
      </h4>
      {stage === 'done' ? (
        <>
          <p role="status" className="text-sm text-success">
            {l.success}
          </p>
          {kit.pages.map((page, i) => (
            <Link
              key={page.slug}
              data-testid={'visual-kit-open-' + i}
              className={row}
              href={'/content/work?type=page&slug=' + encodeURIComponent(slugs[i]) + '&visual=1'}
              prefetch={false}
              target="_blank"
              rel="noopener noreferrer"
            >
              <span className="min-w-0 flex-1 text-sm">
                <bdi lang={language}>{page.name}</bdi>
                <bdi dir="ltr" className="block text-xs text-muted">
                  /{slugs[i]}
                </bdi>
              </span>
              <ExternalLink size={15} aria-hidden className="shrink-0 text-primary" />
            </Link>
          ))}
        </>
      ) : stage === 'browse' ? (
        <>
          {onStylePreview && can('settings:manage') && (
            <button
              type="button"
              className={btnSmSecondary + ' w-full'}
              data-testid="visual-kit-preview"
              onClick={() => onStylePreview({ ...kit.styles })}
            >
              <Palette size={15} aria-hidden />
              {l.preview}
            </button>
          )}
          <p className="text-xs leading-5 text-muted">{labels.insert}</p>
          {kit.pages.map((page, i) => {
            const fits = field.maxItems == null || length + page.blocks.length <= field.maxItems;
            return (
              <button
                type="button"
                data-testid={'visual-kit-page-' + i}
                key={page.slug}
                className={row}
                disabled={!fits || !compatiblePages[i]}
                onClick={() => onInsert(structuredClone(page.blocks))}
              >
                <LibraryPreview blocks={page.blocks} />
                <span className="min-w-0 flex-1">
                  <bdi lang={language} className="block text-[13px] font-medium">
                    {page.name}
                  </bdi>
                  <bdi dir="ltr" className="block text-xs text-muted">
                    /{page.slug}
                  </bdi>
                  {!fits && <span className="text-xs text-warning">{labels.limit}</span>}
                </span>
                <Plus size={14} aria-hidden className="shrink-0 text-primary" />
              </button>
            );
          })}
          {!compatiblePages.every(Boolean) && (
            <p className="text-xs text-warning">{labels.mismatch}</p>
          )}
          {canCreate ? (
            <button
              type="button"
              className={action + ' w-full'}
              data-testid="visual-kit-prepare"
              disabled={!ready}
              onClick={() => setStage('addresses')}
            >
              {l.prepare}
            </button>
          ) : (
            <p className="text-xs text-muted">{l.permission}</p>
          )}
        </>
      ) : (
        <>
          <p className="text-xs leading-5 text-muted">{l.warning}</p>
          {kit.pages.map(({ name, slug }, index) => (
            <label key={slug} className="block space-y-1 text-xs font-medium">
              <bdi lang={language}>{name}</bdi>
              <span className="sr-only">{l.address}</span>
              <input
                type="text"
                dir="ltr"
                data-testid={'visual-kit-slug-' + index}
                className={inputSmClass}
                autoCapitalize="none"
                spellCheck={false}
                autoComplete="off"
                maxLength={120}
                disabled={pending}
                value={slugs[index]}
                aria-invalid={conflicts.includes(slugs[index]) || !valid}
                onChange={(e) => {
                  setConflicts(conflicts.filter((s) => s !== slugs[index]));
                  setError('');
                  setSlugs(slugs.map((s, i) => (i === index ? e.target.value : s)));
                }}
              />
              {conflicts.includes(slugs[index]) && (
                <span className="text-danger">{l.conflict}</span>
              )}
            </label>
          ))}
          {(error || !valid) && (
            <p className="text-xs text-danger" role="alert">
              {error || l.invalid}
            </p>
          )}
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              className={action}
              data-testid="visual-kit-create"
              disabled={!ready || !valid || pending || !!conflicts.length}
              aria-busy={pending}
              onClick={() => void createDrafts()}
            >
              {pending ? t('common.loading') : l.create}
            </button>
            <button
              type="button"
              disabled={pending}
              className={btnSmSecondary}
              onClick={() => setStage('browse')}
            >
              {t('common.cancel')}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
