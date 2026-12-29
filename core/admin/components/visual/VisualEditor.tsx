'use client';

import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  ArrowDown,
  ArrowUp,
  Check,
  Copy,
  Eye,
  EyeOff,
  FileText,
  History,
  Layers,
  LibraryBig,
  Monitor,
  PanelRight,
  Palette,
  CornerLeftUp,
  Pencil,
  Plus,
  Redo2,
  RotateCcw,
  SlidersHorizontal,
  Smartphone,
  Tablet,
  Trash2,
  Undo2,
  X,
  type LucideIcon,
} from 'lucide-react';
import {
  isBlockDesign,
  resolveDesign,
  designLayer,
  widths,
  type BlockDesign,
} from '../../../../packages/visual/design';
import { layoutLabels } from './layoutLabels';
import { copyListItem, newBlockId } from '@/lib/blockIdentity';
import { blockLabels } from '../translation-center/BlockLabels';
import { translatedBlocks } from '../../../../packages/visual/block-matching';
import GlobalDesign, { type SaveState } from './GlobalDesign';
import { useAccess } from '@/lib/access';
import { readStyles, type GlobalStyles } from '../../../../packages/visual/global';
import { accepts, blocksAt, fieldAt, nested, replaceAt, transfer } from './tree';
import { apiFetch } from '@/lib/api';
import type { FieldDefinition } from '@/lib/contentTypes';
import { defaultValues, itemFields, type FieldValues } from '@/lib/fieldValues';
import { useI18n } from '@/lib/i18n';
import ContentFields from '@/components/ContentFields';
import { btnPrimary, btnSecondary } from '@/components/ui';
import Canvas from './Canvas';
import Design from './Design';
import Library from './Library';
import { initial, jump, moveBlock, readPage, record, type DocumentState } from './history';
import { visualLabels } from './labels';
import styles from './VisualEditor.module.css';

const devices = [
  { id: 'desktop', width: widths.desktop, Icon: Monitor },
  { id: 'tablet', width: widths.tablet, Icon: Tablet },
  { id: 'mobile', width: widths.mobile, Icon: Smartphone },
] as const;
type Panel = 'project' | 'content' | 'design' | 'library' | 'layers' | 'history';
type Props = {
  field: FieldDefinition;
  fields: FieldDefinition[];
  values: FieldValues;
  original?: FieldValues;
  language?: string;
  onApply: (changes: FieldValues) => void;
  onClose: () => void;
};
type Site = { saved?: GlobalStyles; theme: string; siteName: string; supported?: string[] };

function Tool({
  icon: Icon,
  label,
  action,
  test,
  pressed,
  disabled,
  danger = false,
  marked,
}: {
  icon: LucideIcon;
  label: string;
  action: () => void;
  test: string;
  pressed?: boolean;
  disabled?: boolean;
  danger?: boolean;
  marked?: boolean;
}) {
  return (
    <button
      type="button"
      data-testid={'visual-' + test}
      aria-label={label}
      title={label}
      className={styles.tool + (danger ? ' text-danger' : '')}
      data-custom={marked || undefined}
      aria-pressed={pressed}
      disabled={disabled}
      onClick={action}
    >
      <Icon size={17} aria-hidden />
    </button>
  );
}

export default function VisualEditor({
  field: rootField,
  fields,
  values,
  original,
  language,
  onApply,
  onClose,
}: Props) {
  const { locale, t } = useI18n();
  const l = visualLabels[locale];
  const modal = useRef<HTMLDialogElement>(null);
  const scroll = useRef<HTMLDivElement>(null);
  const [opening] = useState(() => readPage(values));
  const [timeline, setTimeline] = useState(() => initial(opening, l.initial));
  // Form lists own row identities and their own last-removed item. Invalidate
  // those for a replaced snapshot, but keep focus during ordinary typing.
  const [formVersion, setFormVersion] = useState(0);
  const current = timeline.items[timeline.cursor];
  const { page, active } = current;
  const scope = current.scope ?? [];
  const field = fieldAt(rootField, scope) ?? rootField;
  const blocks = blocksAt(page.blocks, scope);
  const g = layoutLabels[locale];
  const { can } = useAccess();
  const [stylesDraft, setStylesDraft] = useState<GlobalStyles>();
  const [saving, setSaving] = useState<SaveState>();
  const [invalid, setInvalid] = useState(false);
  const selected = blocks[active];
  const [panel, setPanel] = useState<Panel>(selected ? 'content' : 'library');
  const [showPanel, setShowPanel] = useState(!selected || window.innerWidth >= 900);
  const [preview, setPreview] = useState(false);
  const [styleClipboard, setStyleClipboard] = useState<BlockDesign>();
  const [width, setWidth] = useState<number>(
    window.innerWidth < 650 ? widths.mobile : widths.desktop
  );
  const [typedWidth, setTypedWidth] = useState<string>();
  const device = width >= 1024 ? devices[0] : width >= 640 ? devices[1] : devices[2];
  const [available, setAvailable] = useState(width);
  const [site, setSite] = useState<Site>({
    theme: rootField.block_types?.some((b) => b.name === 'service_grid') ? 'studio' : 'default',
    siteName: '',
  });
  const full = field.maxItems != null && blocks.length >= field.maxItems;
  // Project the same shared styles as the site, without saving that projection
  // as a local override when the translator edits copy on the canvas.
  const visible = useMemo(
    () =>
      original
        ? (translatedBlocks(original.blocks, page.blocks, site.theme === 'studio') as FieldValues[])
        : page.blocks,
    [original, page.blocks, site.theme]
  );
  const visibleBlocks = blocksAt(visible, scope);
  const visibleSelected = visibleBlocks[active];
  const sharedDesign = site.theme === 'studio' && visibleSelected?._design !== selected?._design;
  const globalStyles = stylesDraft ?? site.saved ?? {};
  const manage = can('settings:manage') && !!site.saved;
  const pending =
    !!stylesDraft && JSON.stringify(readStyles(stylesDraft)) !== JSON.stringify(site.saved);
  const dirty = pending || JSON.stringify(page) !== JSON.stringify(opening);
  function previewStyles(value: GlobalStyles) {
    if (!manage || saving === 'saving') return;
    setStylesDraft(readStyles(value));
    setSaving(undefined);
  }
  async function saveStyles() {
    if (!manage || !pending || saving === 'saving') return;
    setSaving('saving');
    try {
      const res = await apiFetch('/api/settings/theme', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          expectedTheme: site.theme,
          expectedGlobalStyles: site.saved,
          globalStyles,
        }),
      });
      if (!res.ok) {
        setSaving(res.status === 409 ? 'conflict' : 'error');
        return;
      }
      const result = await res.json();
      setSite((prev) => ({ ...prev, saved: readStyles(result.globalStyles) }));
      setStylesDraft(undefined);
      setSaving('saved');
    } catch {
      setSaving('error');
    }
  }
  const stale = JSON.stringify(readPage(values)) !== JSON.stringify(opening);
  // New pages have no explicit content language yet. Match the template copy.
  const contentLanguage = language || locale;
  const rtl = contentLanguage === 'ar';
  const name = (item: FieldValues) =>
    field.block_types?.find((b) => b.name === item.type)?.label ?? String(item.type ?? '?');
  const blockLabel = selected ? name(selected) : '';
  const children = selected ? itemFields(field, selected) : undefined;
  const childField = nested(field);
  const availableContainers = blocks.flatMap((block, i) => {
    if (
      block.type !== 'container' ||
      i === active ||
      !childField ||
      !selected ||
      !accepts(childField, selected, site.supported)
    )
      return [];
    const count = blocksAt(blocks, [i]).length;
    return count < (childField.maxItems ?? 12) ? [{ i, count }] : [];
  });
  const zoom = Math.min(1, available / width);

  useLayoutEffect(() => {
    const el = modal.current!;
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    el.showModal();
    const observer = new ResizeObserver((entries) => {
      const width = entries[0].contentRect.width;
      if (width) setAvailable(width);
    });
    observer.observe(scroll.current!);
    return () => {
      el.close();
      document.body.style.overflow = previous;
      observer.disconnect();
    };
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    const read = async (path: string) => {
      const res = await apiFetch(path, { signal: ctrl.signal });
      if (res.ok) return res.json();
    };
    void Promise.all([read('/api/settings/theme'), read('/api/themes/blocks')])
      .then(([settings, support]) => {
        if (!ctrl.signal.aborted)
          setSite((prev) => ({
            theme: support?.theme || settings?.theme || prev.theme,
            siteName: settings?.siteName || '',
            supported: support?.pageBlocks,
            saved:
              settings?.globalStyles && (!support?.theme || settings.theme === support.theme)
                ? readStyles(settings.globalStyles)
                : undefined,
          }));
      })
      .catch(() => {
        /* The schema still works offline. */
      });
    return () => ctrl.abort();
  }, []);

  useEffect(() => {
    if (!dirty) return;
    function warn(e: BeforeUnloadEvent) {
      e.preventDefault();
      e.returnValue = true;
    }
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  function focusBlock(index: number, parent = scope, grip = false) {
    if (index < 0) return;
    requestAnimationFrame(() => {
      const path = [...parent, index].join('.');
      const el = scroll.current?.querySelector('[data-visual-index="' + path + '"]');
      if (grip)
        el?.querySelector<HTMLButtonElement>('[data-visual-drag]')?.focus({ preventScroll: true });
      el?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    });
  }
  function select(index: number, focus = false, parent = scope) {
    if (index !== -1 && !blocksAt(page.blocks, parent)[index]) return;
    setInvalid(false);
    setTimeline((prev) => ({
      ...prev,
      items: prev.items.map((entry, i) =>
        i === prev.cursor &&
        (entry.active !== index || (entry.scope ?? []).join('.') !== parent.join('.'))
          ? { ...entry, active: index, scope: parent, group: undefined }
          : entry
      ),
    }));
    if (focus) focusBlock(index, parent);
    if (panel === 'history' || panel === 'library' || panel === 'project') setPanel('content');
  }
  function enter(parent: number[]) {
    if (!fieldAt(rootField, parent)) return;
    const length = blocksAt(page.blocks, parent).length;
    select(length - 1, true, parent);
    open(length ? 'content' : 'library');
  }
  function commit(
    next: DocumentState,
    index: number,
    label: string,
    group?: string,
    parent = scope
  ) {
    const time = Date.now();
    setInvalid(false);
    setTimeline((prev) =>
      record(prev, { page: next, active: index, scope: parent, label, group, time })
    );
  }
  function edit(index: number, next: FieldValues, path: string, parent = scope) {
    const list = blocksAt(page.blocks, parent).slice();
    if (!list[index]) return;
    list[index] = next;
    const property = itemFields(fieldAt(rootField, parent) ?? field, next)?.find(
      (f) => f.name === path.split('.')[0]
    )?.label;
    const label = path.startsWith('_design')
      ? l.design + (path.startsWith('_design.' + device.id + '.') ? ' · ' + l[device.id] : '')
      : property || t('common.edit');
    commit(
      { ...page, blocks: replaceAt(page.blocks, parent, list) },
      index,
      name(next) + ' · ' + label,
      [...parent, index, path].join('.'),
      parent
    );
  }
  function relocate(from: number[], parent: number[], gap: number) {
    const result = transfer(page.blocks, rootField, from, parent, gap, site.supported);
    if (!result) {
      const same = from.slice(0, -1).join('.') === parent.join('.');
      if (!same) setInvalid(true);
      return;
    }
    setFormVersion((v) => v + 1);
    commit({ ...page, blocks: result.blocks }, result.active, l.move, undefined, result.scope);
    focusBlock(result.active, result.scope, true);
  }
  function wrap() {
    const list = blocks.slice();
    list[active] = { type: 'container', _block_id: newBlockId(), blocks: [selected] };
    commit({ ...page, blocks: replaceAt(page.blocks, scope, list) }, active, g.wrap);
    open('design');
  }
  function insert(items: FieldValues[]) {
    if (!items.length || (field.maxItems != null && blocks.length + items.length > field.maxItems))
      return;
    const list = blocks.slice();
    const index = active + 1;
    list.splice(index, 0, ...items.map((item) => copyListItem(field, item)));
    commit(
      { ...page, blocks: replaceAt(page.blocks, scope, list) },
      index,
      t('common.add') + ' · ' + (items.length > 1 ? items.length : name(items[0]))
    );
    setPanel('content');
    setShowPanel(window.innerWidth >= 900);
    focusBlock(index);
  }
  function move(from: number, to: number, parent = scope) {
    const source = blocksAt(page.blocks, parent);
    const next = moveBlock(source, from, to);
    if (next === source) return;
    commit(
      { ...page, blocks: replaceAt(page.blocks, parent, next) },
      to,
      l.move + ' · ' + name(source[from]),
      undefined,
      parent
    );
    focusBlock(to, parent, true);
  }
  function remove() {
    setFormVersion((v) => v + 1);
    const next = blocks.filter((_, i) => i !== active);
    const index = Math.min(active, next.length - 1);
    commit(
      { ...page, blocks: replaceAt(page.blocks, scope, next) },
      index,
      t('common.delete') + ' · ' + blockLabel
    );
    if (!next.length) setPanel('library');
    focusBlock(index);
  }
  function restore(index: number) {
    const next = jump(timeline, index);
    if (next === timeline) return;
    setFormVersion((v) => v + 1);
    setTimeline(next);
    const item = next.items[index];
    if (!blocksAt(item.page.blocks, item.scope ?? []).length && panel !== 'history')
      setPanel('library');
    focusBlock(item.active, item.scope ?? []);
  }
  function close() {
    if (
      saving !== 'saving' &&
      (!dirty ||
        window.confirm(
          pending && JSON.stringify(page) === JSON.stringify(opening) ? g.discard : l.discard
        ))
    )
      onClose();
  }
  function apply() {
    if (stale || saving === 'saving') return;
    if (pending && !window.confirm(g.discard)) {
      open('project');
      return;
    }
    const changes: FieldValues = {};
    for (const key of ['title', 'body', 'blocks'] as const) {
      if (JSON.stringify(page[key]) !== JSON.stringify(opening[key])) changes[key] = page[key];
    }
    if (Object.keys(changes).length) onApply(changes);
    else onClose();
  }

  const tabs: { id: Panel; label: string; Icon: LucideIcon }[] = [
    { id: 'content', label: t('content.title'), Icon: FileText },
    { id: 'design', label: l.design, Icon: SlidersHorizontal },
    { id: 'library', label: l.library, Icon: LibraryBig },
    { id: 'layers', label: l.layers, Icon: Layers },
    { id: 'history', label: l.history, Icon: History },
  ];
  if (manage) tabs.push({ id: 'project', label: g.project, Icon: Palette });
  function open(p: Panel) {
    setPanel(p);
    setShowPanel(true);
  }
  function resize(value: number) {
    if (Number.isInteger(value) && value >= 320 && value <= 2560) {
      setWidth(value);
      focusBlock(active);
    }
  }
  const hasPanel = showPanel && !preview;
  return createPortal(
    <dialog
      className={styles.dialog}
      ref={modal}
      data-testid="visual-editor"
      aria-label={l.name}
      onCancel={(e) => {
        e.preventDefault();
        if (!modal.current?.querySelector('[role="dialog"]')) close();
      }}
      onKeyDownCapture={(e) => {
        if (modal.current?.querySelector('[role="dialog"]')) {
          if (e.key === 'Escape') e.preventDefault();
          return;
        }
        if (!e.nativeEvent.isComposing && (e.ctrlKey || e.metaKey) && !e.altKey) {
          const key = e.key.toLowerCase();
          if (key === 'z' || key === 'y' || e.code === 'KeyZ' || e.code === 'KeyY') {
            e.preventDefault();
            e.stopPropagation();
            restore(timeline.cursor + (key === 'y' || e.code === 'KeyY' || e.shiftKey ? 1 : -1));
          }
        }
      }}
    >
      <div className={styles.bar}>
        <div className={styles.start}>
          <Tool icon={X} label={t('common.close')} test="close" action={close} />
          <div className={styles.title}>
            <strong>{page.title || l.name}</strong>
            <span>{l.hint}</span>
          </div>
          <span className={styles.divider} />
          <Tool
            icon={Undo2}
            label={t('editor.undo')}
            test="undo"
            disabled={!timeline.cursor}
            action={() => restore(timeline.cursor - 1)}
          />
          <Tool
            icon={Redo2}
            label={t('editor.redo')}
            test="redo"
            disabled={timeline.cursor === timeline.items.length - 1}
            action={() => restore(timeline.cursor + 1)}
          />
        </div>
        <div className={styles.devices}>
          {devices.map((item) => (
            <Tool
              key={item.id}
              icon={item.Icon}
              test={item.id}
              label={l[item.id]}
              marked={
                isBlockDesign(visibleSelected?._design) &&
                Object.keys(designLayer(visibleSelected._design, item.id)).length > 0
              }
              action={() => {
                setTypedWidth(undefined);
                resize(item.width);
              }}
              pressed={device === item}
            />
          ))}
          <label
            className="flex items-center gap-1 px-1.5 text-xs tabular-nums text-muted"
            dir="ltr"
          >
            <input
              type="number"
              min={320}
              max={2560}
              inputMode="numeric"
              data-testid="visual-width"
              aria-label={l.width}
              title={l.width + ' · 320–2560 px'}
              className="w-16 rounded-md border border-transparent bg-transparent py-1.5 text-center text-xs text-foreground hover:border-border focus:border-primary focus:bg-surface"
              value={typedWidth ?? width}
              onChange={(event) => {
                setTypedWidth(event.currentTarget.value);
                resize(event.currentTarget.valueAsNumber);
              }}
              onBlur={() => setTypedWidth(undefined)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') event.currentTarget.blur();
              }}
            />
            px
          </label>
        </div>
        <div className={styles.end}>
          <Tool
            icon={preview ? Pencil : Eye}
            label={preview ? t('common.edit') : t('content.preview')}
            test="preview"
            action={() => setPreview(!preview)}
            pressed={preview}
          />
          {!preview && (
            <Tool
              icon={PanelRight}
              label={l.panel}
              test="panel"
              pressed={showPanel}
              action={() => setShowPanel(!showPanel)}
            />
          )}
          <button
            className={btnPrimary + ' ms-1 !px-3'}
            type="button"
            disabled={stale || saving === 'saving'}
            onClick={apply}
            data-testid="visual-apply"
          >
            <Check size={16} aria-hidden />
            <span>{l.apply}</span>
          </button>
        </div>
      </div>
      {invalid && (
        <button
          type="button"
          role="alert"
          className="bg-danger/10 px-5 py-2 text-sm text-danger"
          onClick={() => setInvalid(false)}
        >
          {g.invalid} ×
        </button>
      )}
      {stale && (
        <p className="bg-danger/10 px-5 py-2 text-sm text-danger" role="alert">
          {l.changed}
        </p>
      )}
      <div className={styles.work}>
        <div className={styles.scroll} ref={scroll} data-visual-scroll="">
          <div className={styles.page} data-testid="visual-page" style={{ width, zoom }}>
            <Canvas
              device={device.id}
              blocks={visible}
              globalStyles={globalStyles}
              scope={scope}
              onEnter={enter}
              onTransfer={relocate}
              active={active}
              onSelect={select}
              onEdit={(index, next, path, parent) => {
                const previous = blocksAt(page.blocks, parent)[index];
                if (!previous) return;
                const changed = { ...next };
                if ('_design' in previous) changed._design = previous._design;
                else delete changed._design;
                edit(index, changed, path, parent);
              }}
              onMove={move}
              onPageEdit={(key, v) => {
                if (
                  fields.some(
                    (f) => f.name === key && ['text', 'textarea', 'richtext'].includes(f.type)
                  )
                )
                  commit(
                    { ...page, [key]: v },
                    active,
                    key === 'title' ? t('content.colTitle') : l.size,
                    'page.' + key
                  );
              }}
              siteName={site.siteName}
              title={page.title}
              body={page.body}
              preview={preview}
              theme={site.theme}
              dir={rtl ? 'rtl' : 'ltr'}
              locale={contentLanguage}
              labels={{
                empty: l.empty,
                hidden: l.hidden,
                move: l.move,
                edit: t('common.edit'),
                unsupported: l.unsupported,
              }}
            />
          </div>
          {!preview && !page.blocks.length && (
            <button
              type="button"
              className={btnSecondary + ' mx-auto mt-4 flex w-fit'}
              onClick={() => open('library')}
            >
              <Plus size={17} aria-hidden />
              {l.empty}
            </button>
          )}
        </div>

        {hasPanel && (
          <aside className={styles.sidebar} aria-label={l.panel} data-testid="visual-sidebar">
            <div className={styles.tabs}>
              {tabs.map(({ id, label, Icon }) => (
                <Tool
                  key={id}
                  test={'tab-' + id}
                  marked={id === 'project' && pending}
                  icon={Icon}
                  label={label}
                  pressed={id === panel}
                  action={() => open(id)}
                />
              ))}
            </div>
            <div className={styles.pane} key={panel}>
              <div className="mb-5 flex items-center justify-between gap-2">
                <h2 className="text-lg font-semibold tracking-tight">
                  {tabs.find((tab) => tab.id === panel)?.label}
                </h2>
                <button
                  type="button"
                  className="flex items-center gap-1 rounded-lg bg-primary/10 px-2 py-1.5 text-xs font-medium text-primary hover:bg-primary/15 disabled:opacity-50"
                  disabled={full}
                  hidden={panel === 'library' || panel === 'project'}
                  data-testid="visual-add"
                  onClick={() => open('library')}
                >
                  <Plus size={15} aria-hidden />
                  {t('builder.addBlock')}
                </button>
              </div>
              {panel === 'project' && manage && (
                <GlobalDesign
                  styles={globalStyles}
                  dirty={pending}
                  save={saveStyles}
                  state={saving}
                  update={previewStyles}
                  revert={() => {
                    setStylesDraft(undefined);
                    setSaving(undefined);
                  }}
                />
              )}
              {scope.length > 0 && panel !== 'project' && panel !== 'history' && (
                <button
                  type="button"
                  data-testid="visual-parent"
                  className="mb-4 flex w-full items-center gap-1.5 rounded-lg bg-surface-muted p-2 text-start text-xs font-semibold hover:text-primary"
                  onClick={() => select(scope[scope.length - 1], true, scope.slice(0, -1))}
                >
                  <CornerLeftUp size={15} aria-hidden />
                  {g.up} · {g.scope} {scope.map((i) => i + 1).join('.')}
                </button>
              )}
              {(panel === 'content' || panel === 'design') && selected && (
                <>
                  <select
                    aria-label={l.layers}
                    data-testid="visual-select"
                    className={styles.select}
                    value={active}
                    onChange={(e) => select(Number(e.target.value), true)}
                  >
                    {blocks.map((block, i) => (
                      <option key={i} value={i}>
                        {i + 1}. {name(block)}
                        {typeof block.title === 'string' && block.title ? ' · ' + block.title : ''}
                      </option>
                    ))}
                  </select>
                  <div className="mb-5 mt-2 flex items-center gap-1 border-b border-border pb-3">
                    <Tool
                      test="up"
                      icon={ArrowUp}
                      label={t('builder.moveUp', { label: blockLabel })}
                      action={() => move(active, active - 1)}
                      disabled={!active}
                    />
                    <Tool
                      test="down"
                      icon={ArrowDown}
                      label={t('builder.moveDown', { label: blockLabel })}
                      action={() => move(active, active + 1)}
                      disabled={active === blocks.length - 1}
                    />
                    <Tool
                      test="duplicate"
                      icon={Copy}
                      label={t('builder.duplicate', { label: blockLabel })}
                      action={() => insert([visibleSelected])}
                      disabled={full}
                    />
                    <span className="flex-1" />
                    <Tool
                      test="remove"
                      icon={Trash2}
                      label={t('builder.remove', { label: blockLabel })}
                      action={remove}
                      danger
                    />
                  </div>
                </>
              )}
              {selected && (panel === 'content' || panel === 'design') && (
                <div className="mb-4 flex flex-wrap items-center gap-2 text-xs font-medium text-primary">
                  {selected.type === 'container' && childField && (
                    <button
                      type="button"
                      data-testid="visual-enter"
                      className="w-full rounded-lg bg-primary/10 px-3 py-2 text-start hover:bg-primary/15"
                      onClick={() => enter([...scope, active])}
                    >
                      {g.enter} · {blocksAt(blocks, [active]).length}
                    </button>
                  )}
                  {selected.type === 'container' && panel === 'content' && childField && (
                    <button
                      type="button"
                      className="rounded-lg border border-border px-2 py-1.5"
                      onClick={() => open('design')}
                    >
                      {g.tracks}
                    </button>
                  )}
                  {childField &&
                    (!site.supported || site.supported.includes('container')) &&
                    accepts(childField, selected, site.supported) && (
                      <button
                        type="button"
                        data-testid="visual-wrap"
                        onClick={wrap}
                        className="rounded-lg border border-border px-2 py-1.5 hover:bg-surface-muted"
                      >
                        {g.wrap}
                      </button>
                    )}
                  {scope.length > 0 && (
                    <button
                      type="button"
                      data-testid="visual-lift"
                      className="rounded-lg border border-border px-2 py-1.5 hover:bg-surface-muted"
                      onClick={() =>
                        relocate(
                          [...scope, active],
                          scope.slice(0, -1),
                          scope[scope.length - 1] + 1
                        )
                      }
                    >
                      {g.lift}
                    </button>
                  )}
                  {availableContainers.map(({ i, count }) => (
                    <button
                      type="button"
                      data-testid={'visual-into-' + i}
                      key={i}
                      className="rounded-lg border border-border px-2 py-1.5 hover:bg-surface-muted"
                      onClick={() => relocate([...scope, active], [...scope, i], count)}
                    >
                      {g.into} {i + 1}
                    </button>
                  ))}
                </div>
              )}
              {(panel === 'content' || panel === 'design') && !selected && (
                <button type="button" className={btnSecondary} onClick={() => open('library')}>
                  {l.empty}
                </button>
              )}
              {panel === 'content' &&
                selected &&
                selected.type !== 'container' &&
                (children ? (
                  <div
                    className="space-y-4"
                    key={[formVersion, ...scope, active, selected.type].join('-')}
                  >
                    <ContentFields
                      fields={children}
                      values={selected}
                      prefix={'visual.' + active + '.'}
                      onChange={(key, value, path) =>
                        edit(
                          active,
                          { ...selected, [key]: value },
                          path.split('.').slice(2).join('.')
                        )
                      }
                    />
                  </div>
                ) : (
                  <p className="text-sm text-muted">{t('builder.unknown')}</p>
                ))}
              {panel === 'design' && selected && sharedDesign && (
                <p className="text-sm text-muted">{blockLabels[locale].shared}</p>
              )}
              {panel === 'design' && selected && !sharedDesign && (
                <Design
                  layout={selected.type === 'container'}
                  artwork={selected.type === 'hero' && (site.theme === 'studio' || !selected.image)}
                  cell={scope.length > 0}
                  key={[...scope, active, device.id, formVersion].join('-')}
                  device={device.id}
                  grid={[
                    'features',
                    'gallery',
                    'service_grid',
                    'stats',
                    'steps',
                    'pricing',
                  ].includes(String(selected.type))}
                  clipboard={styleClipboard}
                  onCopy={setStyleClipboard}
                  value={visibleSelected._design}
                  rtl={rtl}
                  update={(value, key) => {
                    const next = { ...selected };
                    if (Object.keys(value).length) next._design = value;
                    else delete next._design;
                    edit(active, next, '_design.' + key);
                  }}
                />
              )}
              {panel === 'library' && (
                <>
                  <div className="mb-5 flex flex-wrap gap-2">
                    {field.block_types?.map((variant) => (
                      <button
                        type="button"
                        className="flex min-w-0 items-center gap-1 rounded-lg border border-border px-2.5 py-2 text-xs font-medium hover:border-primary hover:text-primary disabled:opacity-50"
                        disabled={
                          full || (!!site.supported && !site.supported.includes(variant.name))
                        }
                        key={variant.name}
                        data-testid={'visual-add-' + variant.name}
                        onClick={() =>
                          insert([
                            variant.name === 'container'
                              ? {
                                  type: 'container',
                                  blocks: [],
                                  _design: { tracks: [1, 1], mobile: { tracks: [1] } },
                                }
                              : { type: variant.name, ...defaultValues(variant.children) },
                          ])
                        }
                      >
                        <Plus size={14} aria-hidden />
                        <span className="truncate">{variant.label}</span>
                      </button>
                    ))}
                  </div>
                  <Library
                    root={!scope.length}
                    onStylePreview={
                      manage && saving !== 'saving'
                        ? (value) => {
                            previewStyles(value);
                            open('project');
                          }
                        : undefined
                    }
                    field={field}
                    blocks={blocks}
                    active={active}
                    theme={site.theme}
                    title={page.title}
                    supported={site.supported}
                    locale={contentLanguage}
                    onInsert={insert}
                  />
                </>
              )}
              {panel === 'layers' && (
                <div className="space-y-2">
                  {visibleBlocks.map((block, i) => (
                    <div
                      key={i}
                      className={
                        'flex items-center gap-1 rounded-xl border p-1.5 ' +
                        (active === i ? 'border-primary bg-primary/5' : 'border-border')
                      }
                    >
                      <button
                        type="button"
                        className="flex min-w-0 flex-1 items-center gap-2 p-1.5 text-start"
                        onClick={() => {
                          select(i, true);
                          setPanel('content');
                          if (window.innerWidth < 900) setShowPanel(false);
                        }}
                      >
                        <span className="shrink-0 text-sm font-semibold tabular-nums text-muted">
                          {String(i + 1).padStart(2, '0')}
                        </span>
                        {isBlockDesign(block._design) &&
                          resolveDesign(block._design, device.id).hidden && (
                            <EyeOff
                              size={15}
                              aria-label={l.hidden}
                              className="shrink-0 text-muted"
                            />
                          )}
                        <span className="min-w-0">
                          <strong className="block truncate text-sm font-medium">
                            {name(block)}
                          </strong>
                          <span className="block truncate text-xs text-muted">
                            {typeof block.title === 'string' ? block.title : ''}
                          </span>
                        </span>
                      </button>
                      <Tool
                        test={'layer-up-' + i}
                        icon={ArrowUp}
                        label={t('builder.moveUp', { label: name(block) })}
                        disabled={!i}
                        action={() => move(i, i - 1)}
                      />
                      <Tool
                        test={'layer-down-' + i}
                        icon={ArrowDown}
                        label={t('builder.moveDown', { label: name(block) })}
                        disabled={i === blocks.length - 1}
                        action={() => move(i, i + 1)}
                      />
                    </div>
                  ))}
                  {!blocks.length && (
                    <button className={btnSecondary} type="button" onClick={() => open('library')}>
                      {l.empty}
                    </button>
                  )}
                </div>
              )}
              {panel === 'history' && (
                <ol className="space-y-1" reversed>
                  {timeline.items
                    .map((step, i) => (
                      <li key={i}>
                        <button
                          type="button"
                          onClick={() => restore(i)}
                          data-testid={'visual-history-' + i}
                          className={
                            'flex w-full items-center gap-2 rounded-lg px-3 py-3 text-start text-sm hover:bg-surface-muted ' +
                            (i === timeline.cursor
                              ? 'bg-primary/10 font-semibold text-primary'
                              : i > timeline.cursor
                                ? 'text-muted'
                                : '')
                          }
                          aria-current={i === timeline.cursor ? 'step' : undefined}
                        >
                          {i === timeline.cursor ? (
                            <Check size={15} aria-hidden />
                          ) : (
                            <RotateCcw size={15} aria-hidden />
                          )}
                          <span className="min-w-0 flex-1 break-words">{step.label}</span>
                          {step.time > 0 && (
                            <span className="text-xs tabular-nums text-muted">
                              {new Date(step.time).toLocaleTimeString(locale, {
                                hour: '2-digit',
                                minute: '2-digit',
                              })}
                            </span>
                          )}
                        </button>
                      </li>
                    ))
                    .reverse()}
                </ol>
              )}
            </div>
          </aside>
        )}
      </div>
    </dialog>,
    document.body
  );
}
