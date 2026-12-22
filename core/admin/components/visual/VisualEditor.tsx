'use client';

import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  ArrowDown,
  ArrowUp,
  Check,
  Copy,
  Eye,
  FileText,
  History,
  Layers,
  LibraryBig,
  Monitor,
  PanelRight,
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
  { id: 'desktop', width: 1280, Icon: Monitor },
  { id: 'tablet', width: 768, Icon: Tablet },
  { id: 'mobile', width: 390, Icon: Smartphone },
] as const;
type Panel = 'content' | 'design' | 'library' | 'layers' | 'history';
type Props = {
  field: FieldDefinition;
  fields: FieldDefinition[];
  values: FieldValues;
  language?: string;
  onApply: (changes: FieldValues) => void;
  onClose: () => void;
};
type Site = { theme: string; siteName: string; supported?: string[] };

function Tool({
  icon: Icon,
  label,
  action,
  test,
  pressed,
  disabled,
  danger = false,
}: {
  icon: LucideIcon;
  label: string;
  action: () => void;
  test: string;
  pressed?: boolean;
  disabled?: boolean;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      data-testid={'visual-' + test}
      aria-label={label}
      title={label}
      className={styles.tool + (danger ? ' text-danger' : '')}
      aria-pressed={pressed}
      disabled={disabled}
      onClick={action}
    >
      <Icon size={17} aria-hidden />
    </button>
  );
}

export default function VisualEditor({ field, fields, values, language, onApply, onClose }: Props) {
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
  const { blocks } = page;
  const selected = blocks[active];
  const [panel, setPanel] = useState<Panel>(selected ? 'content' : 'library');
  const [showPanel, setShowPanel] = useState(!selected || window.innerWidth >= 900);
  const [preview, setPreview] = useState(false);
  const [device, setDevice] = useState<(typeof devices)[number]>(
    window.innerWidth < 650 ? devices[2] : devices[0]
  );
  const [available, setAvailable] = useState(device.width as number);
  const [site, setSite] = useState<Site>({
    theme: field.block_types?.some((b) => b.name === 'service_grid') ? 'studio' : 'default',
    siteName: '',
  });
  const full = field.maxItems != null && blocks.length >= field.maxItems;
  const dirty = JSON.stringify(page) !== JSON.stringify(opening);
  const stale = JSON.stringify(readPage(values)) !== JSON.stringify(opening);
  const rtl = language === 'ar';
  const name = (item: FieldValues) =>
    field.block_types?.find((b) => b.name === item.type)?.label ?? String(item.type ?? '?');
  const blockLabel = selected ? name(selected) : '';
  const children = selected ? itemFields(field, selected) : undefined;
  const zoom = Math.min(1, available / device.width);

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

  function focusBlock(index: number) {
    if (index < 0) return;
    requestAnimationFrame(() => {
      const el = scroll.current?.querySelector('[data-visual-index="' + index + '"]');
      el?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    });
  }
  function select(index: number, focus = false) {
    if (!blocks[index]) return;
    setTimeline((prev) => ({
      ...prev,
      items: prev.items.map((entry, i) =>
        i === prev.cursor && entry.active !== index
          ? { ...entry, active: index, group: undefined }
          : entry
      ),
    }));
    if (focus) focusBlock(index);
    if (panel === 'history' || panel === 'library') setPanel('content');
  }
  function commit(next: DocumentState, index: number, label: string, group?: string) {
    const time = Date.now();
    setTimeline((prev) => record(prev, { page: next, active: index, label, group, time }));
  }
  function edit(index: number, next: FieldValues, path: string) {
    if (!blocks[index]) return;
    const list = blocks.slice();
    list[index] = next;
    const property = itemFields(field, next)?.find((f) => f.name === path.split('.')[0])?.label;
    const label = path.startsWith('_design') ? l.design : property || t('common.edit');
    commit({ ...page, blocks: list }, index, name(next) + ' · ' + label, index + '.' + path);
  }
  function insert(items: FieldValues[]) {
    if (!items.length || (field.maxItems != null && blocks.length + items.length > field.maxItems))
      return;
    const list = blocks.slice();
    const index = active + 1;
    list.splice(index, 0, ...structuredClone(items));
    commit(
      { ...page, blocks: list },
      index,
      t('common.add') + ' · ' + (items.length > 1 ? items.length : name(items[0]))
    );
    setPanel('content');
    setShowPanel(window.innerWidth >= 900);
    focusBlock(index);
  }
  function move(from: number, to: number) {
    const next = moveBlock(blocks, from, to);
    if (next === blocks) return;
    commit({ ...page, blocks: next }, to, l.move + ' · ' + name(blocks[from]));
    focusBlock(to);
  }
  function remove() {
    setFormVersion((v) => v + 1);
    const next = blocks.filter((_, i) => i !== active);
    const index = Math.min(active, next.length - 1);
    commit({ ...page, blocks: next }, index, t('common.delete') + ' · ' + blockLabel);
    if (!next.length) setPanel('library');
    focusBlock(index);
  }
  function restore(index: number) {
    const next = jump(timeline, index);
    if (next === timeline) return;
    setFormVersion((v) => v + 1);
    setTimeline(next);
    if (!next.items[index].page.blocks.length && panel !== 'history') setPanel('library');
    focusBlock(next.items[index].active);
  }
  function close() {
    if (!dirty || window.confirm(l.discard)) onClose();
  }
  function apply() {
    if (stale) return;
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
  function open(p: Panel) {
    setPanel(p);
    setShowPanel(true);
  }
  const dimension = device.width + ' px';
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
              action={() => setDevice(item)}
              pressed={device === item}
            />
          ))}
          <span className="px-1.5 text-xs tabular-nums text-muted" dir="ltr">
            {dimension}
          </span>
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
            disabled={stale}
            onClick={apply}
            data-testid="visual-apply"
          >
            <Check size={16} aria-hidden />
            <span>{l.apply}</span>
          </button>
        </div>
      </div>
      {stale && (
        <p className="bg-danger/10 px-5 py-2 text-sm text-danger" role="alert">
          {l.changed}
        </p>
      )}
      <div className={styles.work}>
        <div className={styles.scroll} ref={scroll} data-visual-scroll="">
          <div
            className={styles.page}
            data-testid="visual-page"
            style={{ width: device.width, zoom }}
          >
            <Canvas
              blocks={blocks}
              active={active}
              onSelect={select}
              onEdit={edit}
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
              locale={language}
              labels={{
                empty: l.empty,
                move: l.move,
                edit: t('common.edit'),
                unsupported: l.unsupported,
              }}
            />
          </div>
          {!preview && !blocks.length && (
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
                  hidden={panel === 'library'}
                  data-testid="visual-add"
                  onClick={() => open('library')}
                >
                  <Plus size={15} aria-hidden />
                  {t('builder.addBlock')}
                </button>
              </div>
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
                      action={() => insert([selected])}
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
              {(panel === 'content' || panel === 'design') && !selected && (
                <button type="button" className={btnSecondary} onClick={() => open('library')}>
                  {l.empty}
                </button>
              )}
              {panel === 'content' &&
                selected &&
                (children ? (
                  <div
                    className="space-y-4"
                    key={formVersion + '-' + active + '-' + String(selected.type)}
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
              {panel === 'design' && selected && (
                <Design
                  key={active}
                  value={selected._design}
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
                          insert([{ type: variant.name, ...defaultValues(variant.children) }])
                        }
                      >
                        <Plus size={14} aria-hidden />
                        <span className="truncate">{variant.label}</span>
                      </button>
                    ))}
                  </div>
                  <Library
                    field={field}
                    blocks={blocks}
                    active={active}
                    theme={site.theme}
                    title={page.title}
                    supported={site.supported}
                    locale={language}
                    onInsert={insert}
                  />
                </>
              )}
              {panel === 'layers' && (
                <div className="space-y-2">
                  {blocks.map((block, i) => (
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
