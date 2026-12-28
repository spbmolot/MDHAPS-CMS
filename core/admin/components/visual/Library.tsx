'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { Plus, Save, Search, Trash2, X } from 'lucide-react';
import SectionLibrary from '@/components/SectionLibrary';
import { btnSmDanger, btnSmSecondary, inputSmClass } from '@/components/ui';
import { useAccess } from '@/lib/access';
import { apiFetch, API_URL } from '@/lib/api';
import type { FieldDefinition } from '@/lib/contentTypes';
import { isObject, type FieldValues } from '@/lib/fieldValues';
import { isSupportedLocale, useI18n } from '@/lib/i18n';

import { libraryLabels } from './LibraryLabels';
import LibraryPreview from './LibraryPreview';
import LibraryKitPicker from './LibraryKitPicker';
import type { GlobalStyles } from '../../../../packages/visual/global';
import {
  compatible,
  containsTemplate,
  readTemplates,
  sectionIds,
  starterTemplates,
  typeTitle,
  type PageTemplate,
} from './LibraryTemplates';

type Props = {
  field: FieldDefinition;
  blocks: FieldValues[];
  active: number;
  onInsert: (items: FieldValues[]) => void;
  theme: string;
  title: string;
  locale?: string;
  supported?: string[];
  root?: boolean;
  onStylePreview?: (styles: GlobalStyles) => void;
};

const categories = ['all', 'pages', 'sections', 'saved'] as const;

export default function Library(props: Props) {
  const { account } = useAccess();
  // Remount on account or site changes so a preceding session never supplies
  // another editor's local drafts, even for one render.
  const site = API_URL.startsWith('http') ? new URL(API_URL).origin : '';
  const storageKey = 'mdhaps.visual.pages.v1:' + JSON.stringify([site, account.id, props.theme]);
  return <LibraryPanel {...props} key={storageKey} storageKey={storageKey} />;
}

function LibraryPanel({
  field,
  blocks,
  active,
  onInsert,
  theme,
  title,
  locale,
  supported,
  root = false,
  onStylePreview,
  storageKey,
}: Props & { storageKey: string }) {
  const { t, locale: ui } = useI18n();
  const { can } = useAccess();
  const labels = libraryLabels[ui];
  const copy = labels.catalog;
  const [category, setCategory] = useState<(typeof categories)[number]>('all');
  const [query, setQuery] = useState('');
  const search = useRef<HTMLInputElement>(null);
  const language = locale && isSupportedLocale(locale) ? locale : ui;
  const [services, setServices] = useState<string[]>([]);
  const [templates, setTemplates] = useState<PageTemplate[]>([]);
  const [name, setName] = useState(title.slice(0, 100));
  const [error, setError] = useState(false);
  const serviceLimit =
    field.block_types
      ?.find((item) => item.name === 'service_grid')
      ?.children.find((f) => f.name === 'services')?.maxItems ?? 3;
  const full = field.maxItems != null && blocks.length >= field.maxItems;
  const selected = blocks[active];
  const currentValid =
    compatible(field, blocks, supported) &&
    !/[?&](?:preview|draft|access|refresh)_token=/i.test(JSON.stringify([name, blocks]));

  useEffect(() => {
    if (theme !== 'studio') return;
    const controller = new AbortController();
    apiFetch('/api/content/service?status=published&limit=3', { signal: controller.signal })
      .then(async (r) => {
        if (!r.ok) return;
        const data: { items: { slug: string }[] } = await r.json();
        if (!controller.signal.aborted) setServices(data.items.map((entry) => entry.slug));
      })
      .catch(() => {
        /* The independent page and hero templates are still usable. */
      });
    return () => controller.abort();
  }, [theme]);

  useEffect(() => {
    const load = () => {
      try {
        setTemplates(readTemplates(storageKey));
        setError(false);
      } catch {
        setError(true);
      }
    };
    load();
    const changed = (e: StorageEvent) => {
      if (e.key === storageKey || !e.key) load();
    };
    window.addEventListener('storage', changed);
    return () => window.removeEventListener('storage', changed);
  }, [storageKey]);

  function persist(update: (current: PageTemplate[]) => PageTemplate[]) {
    try {
      const next = update(readTemplates(storageKey));
      localStorage.setItem(storageKey, JSON.stringify(next));
      setTemplates(next);
      setError(false);
    } catch {
      setError(true);
    }
  }

  function save() {
    if (!name.trim() || !currentValid) return;
    setQuery('');
    persist((current) => {
      // Never overwrite another named layout, including one saved in another tab.
      let label = name.trim();
      let copy = 2;
      while (current.some((item) => item.name === label)) {
        label = name.trim().slice(0, 90) + ' (' + copy++ + ')';
      }
      return [{ name: label, blocks: structuredClone(blocks) }, ...current];
    });
  }

  const { pages, sections } = useMemo(
    () => starterTemplates(field, theme, libraryLabels[language], services.slice(0, serviceLimit)),
    [field, theme, language, services, serviceLimit]
  );
  function tile(item: PageTemplate, id: string, localIndex?: number) {
    const local = localIndex !== undefined;
    const fits = field.maxItems == null || item.blocks.length + blocks.length <= field.maxItems;
    const ok = compatible(field, item.blocks, supported);
    if ((!ok && !local) || !containsTemplate(item, query, field, labels, libraryLabels[language]))
      return null;
    const section = id.startsWith('section-');
    return (
      <div key={id} className="flex min-w-0 items-center gap-1">
        <button
          type="button"
          disabled={!ok || !fits}
          onClick={() => onInsert(structuredClone(item.blocks))}
          data-testid={'visual-template-' + id}
          className="flex min-w-0 flex-1 scroll-mt-32 items-center gap-2.5 rounded-xl border border-border bg-surface p-2 text-start hover:border-primary hover:bg-primary/5 focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-60"
        >
          <LibraryPreview blocks={item.blocks} />
          <span className="min-w-0 flex-1">
            <bdi
              lang={local ? undefined : language}
              className="block break-words text-[13px] font-medium leading-5"
            >
              {item.name}
            </bdi>
            <span className="block text-xs text-muted">
              {!ok ? (
                labels.mismatch
              ) : !fits ? (
                labels.limit
              ) : section ? (
                <>
                  <span className="sr-only">{t('library.insert')} </span>
                  {typeTitle(field, String(item.blocks[0].type), labels)}
                </>
              ) : (
                t('library.insert') + ' · ' + item.blocks.length.toLocaleString(ui)
              )}
            </span>
          </span>
          <Plus aria-hidden size={16} className="shrink-0 text-primary" />
        </button>
        {local && (
          <button
            type="button"
            data-testid={'visual-template-remove-' + localIndex}
            aria-label={t('builder.remove', { label: item.name })}
            className={btnSmDanger}
            onClick={() => {
              if (window.confirm(labels.remove))
                persist((current) => current.filter((other) => other.name !== item.name));
            }}
          >
            <Trash2 size={15} aria-hidden />
          </button>
        )}
      </div>
    );
  }

  const sectionKeys = sectionIds(sections);
  const include = (group: string) => category === 'all' || category === group;
  const pageTiles = include('pages')
    ? pages.map((item, i) => tile(item, 'page-' + i)).filter(Boolean)
    : [];
  const sectionTiles = include('sections')
    ? sections.map((item, i) => tile(item, sectionKeys[i])).filter(Boolean)
    : [];
  const savedTiles = include('saved')
    ? templates.map((item, i) => tile(item, 'local-' + i, i)).filter(Boolean)
    : [];
  const count = pageTiles.length + sectionTiles.length + savedTiles.length;
  const showEmpty = !count && (!!query.trim() || category === 'pages' || category === 'sections');
  const heading = (label: string, n: number) => (
    <h3 className="flex items-center gap-2 text-sm font-semibold">
      {label}
      <span className="rounded-md bg-surface-muted px-1.5 py-0.5 text-xs font-medium text-muted">
        {n.toLocaleString(ui)}
      </span>
    </h3>
  );

  return (
    <div className="min-w-0 space-y-4" data-testid="visual-templates">
      <div className="sticky top-0 z-10 space-y-2 border-b border-border bg-surface pb-3 pt-1">
        <div className="relative">
          <Search
            size={15}
            aria-hidden
            className="pointer-events-none absolute start-2.5 top-1/2 -translate-y-1/2 text-muted"
          />
          <input
            ref={search}
            type="search"
            data-testid="visual-template-search"
            className={inputSmClass + ' !px-8 [&::-webkit-search-cancel-button]:appearance-none'}
            placeholder={copy.search}
            aria-label={copy.search}
            value={query}
            maxLength={100}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Escape' && query && !e.nativeEvent.isComposing) {
                e.preventDefault();
                setQuery('');
              }
            }}
          />
          {!!query && (
            <button
              type="button"
              aria-label={copy.clear}
              className="absolute end-1 top-1/2 grid size-7 -translate-y-1/2 place-items-center rounded-lg text-muted hover:bg-surface-muted hover:text-foreground"
              onClick={() => {
                setQuery('');
                search.current?.focus();
              }}
            >
              <X size={15} aria-hidden />
            </button>
          )}
        </div>
        <div
          role="group"
          aria-label={copy.search}
          className="flex flex-wrap gap-1 rounded-xl bg-surface-muted p-1"
        >
          {categories.map((key, i) => (
            <button
              key={key}
              type="button"
              aria-pressed={category === key}
              data-testid={'visual-template-filter-' + key}
              onClick={() => setCategory(key)}
              className={
                'grow whitespace-nowrap rounded-lg px-1.5 py-1.5 text-xs font-medium focus-visible:ring-2 focus-visible:ring-ring ' +
                (category === key
                  ? 'bg-surface text-primary shadow-sm'
                  : 'text-muted hover:text-foreground')
              }
            >
              {copy.filters[i]}
            </button>
          ))}
        </div>
        <div role="status" className={showEmpty ? 'text-xs text-muted' : 'sr-only'}>
          {showEmpty ? copy.empty : count ? copy.search + ' · ' + count.toLocaleString(ui) : null}
        </div>
      </div>
      {root && (
        <div hidden={!include('pages') || !!query.trim()}>
          <LibraryKitPicker
            key={language}
            field={field}
            language={language}
            supported={supported}
            length={blocks.length}
            onInsert={onInsert}
            onStylePreview={onStylePreview}
          />
        </div>
      )}
      {selected && <p className="text-xs leading-5 text-muted">{labels.insert}</p>}
      {pageTiles.length > 0 && (
        <div className="space-y-2">
          {heading(labels.pages, pageTiles.length)}
          {pageTiles}
        </div>
      )}
      {sectionTiles.length > 0 && (
        <div className="space-y-2">
          {heading(labels.sections, sectionTiles.length)}
          {sectionTiles}
        </div>
      )}
      {include('saved') && (
        <div className="space-y-2 border-t border-border pt-4">
          {heading(labels.mine, savedTiles.length)}
          <p className="text-xs leading-5 text-muted">{labels.local}</p>
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              data-testid="visual-template-name"
              className={inputSmClass + ' min-w-0 flex-1 basis-28'}
              maxLength={100}
              aria-label={labels.name}
              placeholder={labels.name}
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  save();
                }
              }}
            />
            <button
              type="button"
              data-testid="visual-template-save"
              className={btnSmSecondary}
              disabled={!name.trim() || !currentValid}
              onClick={save}
            >
              <Save size={15} aria-hidden />
              {t('common.save')}
            </button>
          </div>
          {!!blocks.length && !currentValid && (
            <p className="text-xs text-warning">{labels.mismatch}</p>
          )}
          {error && (
            <p className="text-sm text-danger" role="alert">
              {labels.unavailable}
            </p>
          )}
          {savedTiles}
        </div>
      )}
      {can('content:read') && (
        <SectionLibrary
          items={selected ? blocks : []}
          sourceIndex={active}
          readOnly={false}
          full={full}
          accepts={(item) => isObject(item) && compatible(field, [item], supported)}
          insert={(item) => isObject(item) && onInsert([item])}
        />
      )}
    </div>
  );
}
