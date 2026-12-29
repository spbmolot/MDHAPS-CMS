'use client';

import { useRef, useState, type DragEvent } from 'react';
import { EyeOff, GripVertical } from 'lucide-react';
import { API_URL } from '@/lib/api';
import { ContainerSection } from '../../../../themes/default/components/container-section';
import { globalStyleProps, globalCss, type GlobalStyles } from '../../../../packages/visual/global';
import { blocksAt } from './tree';
import { BrandMark } from '@/components/BrandMark';
import type { FieldValues } from '@/lib/fieldValues';
import {
  canvasDesignCss,
  chromeProps,
  layers,
  hiddenOn,
  isBlockDesign,
  resolveDesign,
  type Viewport,
} from '../../../../packages/visual/design';
import { CanvasBlock, useServices } from './CanvasBlocks';
import { CanvasRichText, Inline } from './CanvasFields';
import styles from './Canvas.module.css';

interface CanvasProps {
  // A read-only embed has no device picker. Its own container sets the breakpoint.
  device?: Viewport;
  blocks: FieldValues[];
  active: number;
  scope?: number[];
  globalStyles?: GlobalStyles;
  onTransfer?: (path: number[], parent: number[], gap: number) => void;
  onEnter?: (path: number[]) => void;
  onSelect: (index: number, focus: boolean, scope: number[]) => void;
  onEdit: (index: number, next: FieldValues, path: string, scope: number[]) => void;
  onPageEdit?: (field: 'title' | 'body', value: string) => void;
  onMove: (from: number, to: number, scope: number[]) => void;
  theme: string;
  preview: boolean;
  dir: 'ltr' | 'rtl';
  locale?: string;
  title: string;
  body: string;
  siteName: string;
  labels: { hidden: string; empty: string; move: string; edit: string; unsupported: string };
}

export default function Canvas({
  device,
  scope = [],
  globalStyles,
  onTransfer,
  onEnter,
  blocks,
  active,
  onSelect,
  onEdit,
  onPageEdit,
  onMove,
  theme,
  preview,
  dir,
  locale,
  title,
  body,
  siteName,
  labels,
}: CanvasProps) {
  const studio = theme === 'studio';
  const catalogs = studio ? blocks.filter((block) => block.type === 'service_grid') : [];
  const serviceDevices = layers.filter((layer) =>
    catalogs.some((block) => !hiddenOn(block._design).includes(layer))
  );
  const services = useServices(catalogs, locale);
  const [editingBody, setEditingBody] = useState(false);
  const hasBody = (editingBody && !preview) || !!body.replace(/<p><\/p>/g, '').trim();
  const standalone =
    !hasBody &&
    blocks[0]?.type === 'hero' &&
    (!preview || (typeof blocks[0].title === 'string' && !!blocks[0].title.trim()));
  const heroes = studio ? blocks.filter((item) => item.type === 'hero') : [];
  const primaryHero =
    studio && heroes.find((hero) => !hiddenOn(hero._design).includes(device ?? 'desktop'));
  const fallback = studio
    ? layers.filter((layer) => heroes.every((hero) => hiddenOn(hero._design).includes(layer)))
    : standalone
      ? hiddenOn(blocks[0]._design)
      : [];
  const editPage = !preview && onPageEdit;
  const root = useRef<HTMLDivElement>(null);
  const from = useRef<number[] | null>(null);
  const [edge, setEdge] = useState<{ id: string; side: string } | null>(null);
  const clear = () => {
    from.current = null;
    setEdge(null);
  };
  function insertion(event: DragEvent<HTMLDivElement>, source: number[]) {
    const row = (event.target as Element).closest<HTMLElement>('[data-visual-index]');
    if (!row)
      return { parent: [], gap: blocks.length, id: String(blocks.length - 1), side: 'after' };
    const id = row.dataset.visualIndex!;
    const target = id.split('.').map(Number);
    const index = target[target.length - 1];
    const parent = target.slice(0, -1);
    const bounds = row.getBoundingClientRect();
    const item = blocksAt(blocks, parent)[index];
    const y = (event.clientY - bounds.top) / bounds.height;
    const same = source.slice(0, -1).join('.') === parent.join('.');
    if (
      item?.type === 'container' &&
      y > 0.2 &&
      y < 0.8 &&
      blocksAt(blocks, source.slice(0, -1))[source[source.length - 1]]?.type !== 'container'
    )
      return { parent: target, gap: blocksAt(blocks, target).length, id, side: 'inside' };
    const after = y >= (same && index > source[source.length - 1] ? 0.4 : 0.6);
    return { parent, gap: index + Number(after), id, side: after ? 'after' : 'before' };
  }
  function renderBlock(block: FieldValues, index: number, parent: number[]): React.ReactNode {
    const path = [...parent, index];
    const id = path.join('.');
    const selected = index === active && parent.join('.') === scope.join('.');
    const hidden =
      device && isBlockDesign(block._design) && resolveDesign(block._design, device).hidden;
    if (preview && hidden) return null;
    return (
      <div
        key={typeof block._block_id === 'string' ? block._block_id : id + '-' + block.type}
        className={styles.row}
        style={preview && !device ? { display: 'contents' } : undefined}
        data-visual-index={id}
        data-nested={path.length > 1 || undefined}
        data-active={!preview && selected ? 'true' : undefined}
        data-editable={!preview ? 'true' : undefined}
        data-edge={edge?.id === id ? edge.side : undefined}
        onFocusCapture={(event) => {
          if (
            !preview &&
            !selected &&
            event.target.closest('[data-visual-index]') === event.currentTarget
          )
            onSelect(index, false, parent);
        }}
        onClick={(event) => {
          if (
            !preview &&
            (event.target as Element).closest('[data-visual-index]') === event.currentTarget
          )
            onSelect(index, false, parent);
        }}
      >
        {!preview && (
          <button
            type="button"
            draggable
            className={styles.grip}
            aria-label={labels.move + ' · ' + (index + 1)}
            title={labels.move}
            data-visual-drag={id}
            onDragStart={(event) => {
              from.current = path;
              event.dataTransfer.effectAllowed = 'move';
              event.dataTransfer.setData('application/x-mdhaps-block', id);
            }}
            onKeyDown={(event) => {
              if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
                event.preventDefault();
                onMove(index, index + (event.key === 'ArrowUp' ? -1 : 1), parent);
              }
            }}
          >
            <GripVertical size={17} aria-hidden />
          </button>
        )}
        {hidden ? (
          <button
            type="button"
            data-visual-hidden
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-border-strong bg-surface-muted p-3 text-sm text-muted"
          >
            <EyeOff size={16} aria-hidden />
            <span className="truncate">
              {labels.hidden}
              {typeof block.title === 'string' && block.title && ' · ' + block.title}
            </span>
          </button>
        ) : block.type === 'container' && parent.length < 2 ? (
          <ContainerSection
            block={block}
            uploadBase={API_URL}
            editing={!preview}
            empty={
              !preview && (
                <button
                  type="button"
                  className={styles.empty}
                  data-visual-enter={id}
                  onClick={(e) => {
                    e.stopPropagation();
                    onEnter?.(path);
                  }}
                >
                  {labels.empty}
                </button>
              )
            }
            render={(child, i) => renderBlock(child, i, path)}
          />
        ) : (
          <CanvasBlock
            block={block}
            first={studio ? block === primaryHero : standalone && index === 0}
            studio={studio}
            locale={locale}
            label={labels.edit}
            unsupported={labels.unsupported}
            services={services}
            serviceDevices={serviceDevices}
            change={preview ? undefined : (next, path) => onEdit(index, next, path, parent)}
          />
        )}
      </div>
    );
  }
  return (
    <div
      ref={root}
      {...globalStyleProps(globalStyles, true)}
      className={styles.site + ' ' + (studio ? styles.studio : styles.standard)}
      dir={dir}
      lang={locale || undefined}
      data-visual-canvas
      onDragOverCapture={(event) => {
        event.preventDefault();
        if (preview || from.current === null) return;
        event.stopPropagation();
        event.dataTransfer.dropEffect = 'move';
        setEdge(insertion(event, from.current));
      }}
      onDropCapture={(event) => {
        event.preventDefault();
        event.stopPropagation();
        if (!preview && from.current !== null) {
          const { parent, gap } = insertion(event, from.current);
          onTransfer?.(from.current, parent, gap);
        }
        clear();
      }}
      onDragEnd={clear}
    >
      <style>{globalCss + canvasDesignCss}</style>
      <div className={styles.shell} data-visual-shell="">
        <div className={styles.header}>
          {studio ? (
            <svg aria-hidden="true" viewBox="0 0 44 40" width="44" height="40">
              <path
                fill="currentColor"
                d="M1 12 21 1v10L1 23zm0 14 20-12v10L1 36zm23-25 19 11v24L24 24z"
              />
              <path fill="var(--brand-text)" d="M12 33l10-6 10 6-10 6z" />
            </svg>
          ) : (
            <BrandMark />
          )}
          <span>{siteName || 'MDHAPS'}</span>
        </div>
        <div className={styles.page}>
          {fallback.length > 0 && title && (
            <h1 className={styles.display} {...chromeProps(fallback)}>
              {title}
            </h1>
          )}
          {!studio && !standalone && (
            <div
              className={styles.column}
              onFocusCapture={(event) =>
                setEditingBody(event.target.dataset.visualField === 'body')
              }
              onBlurCapture={() => setEditingBody(false)}
            >
              <h1 className={styles.display}>
                <Inline
                  label={labels.edit}
                  path="title"
                  value={title}
                  change={editPage ? (value) => editPage('title', value) : undefined}
                />
              </h1>
              {hasBody && (
                <CanvasRichText
                  label={labels.edit}
                  path="body"
                  value={body}
                  change={editPage ? (value) => editPage('body', value) : undefined}
                />
              )}
            </div>
          )}
          {!blocks.length && !preview && <div className={styles.empty}>{labels.empty}</div>}
          {blocks.map((block, i) => renderBlock(block, i, []))}
        </div>
      </div>
    </div>
  );
}
