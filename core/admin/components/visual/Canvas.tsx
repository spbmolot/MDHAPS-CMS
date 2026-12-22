'use client';

import { useRef, useState, type DragEvent } from 'react';
import { GripVertical } from 'lucide-react';
import { BrandMark } from '@/components/BrandMark';
import type { FieldValues } from '@/lib/fieldValues';
import { designCss } from '../../../../packages/visual/design';
import { CanvasBlock, useServices } from './CanvasBlocks';
import { CanvasRichText, Inline } from './CanvasFields';
import styles from './Canvas.module.css';

interface CanvasProps {
  blocks: FieldValues[];
  active: number;
  onSelect: (index: number) => void;
  onEdit: (index: number, next: FieldValues, path: string) => void;
  onPageEdit?: (field: 'title' | 'body', value: string) => void;
  onMove: (from: number, to: number) => void;
  theme: string;
  preview: boolean;
  dir: 'ltr' | 'rtl';
  locale?: string;
  title: string;
  body: string;
  siteName: string;
  labels: { empty: string; move: string; edit: string; unsupported: string };
}

export default function Canvas({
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
  const hasServices = studio && blocks.some((block) => block.type === 'service_grid');
  const services = useServices(hasServices ? blocks : [], locale);
  const [editingBody, setEditingBody] = useState(false);
  const hasBody = (editingBody && !preview) || !!body.replace(/<p><\/p>/g, '').trim();
  const standalone =
    !hasBody &&
    blocks[0]?.type === 'hero' &&
    (!preview || (typeof blocks[0].title === 'string' && !!blocks[0].title.trim()));
  const editPage = !preview && onPageEdit;
  const root = useRef<HTMLDivElement>(null);
  const from = useRef<number | null>(null);
  const [edge, setEdge] = useState<number | null>(null);
  const clear = () => {
    from.current = null;
    setEdge(null);
  };
  const move = (before: number, after: number) => {
    if (before === after || after < 0 || after >= blocks.length) return;
    onMove(before, after);
    requestAnimationFrame(() => {
      root.current
        ?.querySelector<HTMLButtonElement>('[data-visual-drag="' + after + '"]')
        ?.focus({ preventScroll: true });
      root.current
        ?.querySelector<HTMLElement>('[data-visual-index="' + after + '"]')
        ?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    });
  };

  // Use gaps rather than row indices. Dropping on the middle of another
  // section moves to its place, irrespective of the direction of movement.
  function insertion(event: DragEvent<HTMLDivElement>, source: number) {
    const rows = event.currentTarget.querySelectorAll<HTMLElement>('[data-visual-index]');
    for (let i = 0; i < rows.length; i++) {
      const bounds = rows[i].getBoundingClientRect();
      if (event.clientY < bounds.top + bounds.height * (i > source ? 0.4 : 0.6)) return i;
    }
    return rows.length;
  }
  return (
    <div
      ref={root}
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
          const gap = insertion(event, from.current);
          move(from.current, gap > from.current ? gap - 1 : gap);
        }
        clear();
      }}
      onDragEnd={clear}
    >
      <style>{designCss}</style>
      <div className={styles.shell}>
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
          {blocks.map((block, index) => (
            <div
              key={index + '-' + block.type}
              className={styles.row}
              data-visual-index={index}
              data-active={!preview && index === active ? 'true' : undefined}
              data-editable={!preview ? 'true' : undefined}
              data-edge={
                edge === index
                  ? 'before'
                  : edge === blocks.length && index === edge - 1
                    ? 'after'
                    : undefined
              }
              onFocusCapture={() => {
                if (!preview && active !== index) onSelect(index);
              }}
              onClick={() => {
                if (!preview) onSelect(index);
              }}
            >
              {!preview && (
                <button
                  type="button"
                  draggable
                  className={styles.grip}
                  aria-label={labels.move + ' · ' + (index + 1)}
                  title={labels.move}
                  data-visual-drag={index}
                  onDragStart={(event) => {
                    from.current = index;
                    event.dataTransfer.effectAllowed = 'move';
                    event.dataTransfer.setData('application/x-mdhaps-block', String(index));
                  }}
                  onKeyDown={(event) => {
                    if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
                      event.preventDefault();
                      move(index, index + (event.key === 'ArrowUp' ? -1 : 1));
                    }
                  }}
                >
                  <GripVertical size={17} aria-hidden />
                </button>
              )}
              <CanvasBlock
                block={block}
                first={standalone && index === 0}
                studio={studio}
                locale={locale}
                label={labels.edit}
                unsupported={labels.unsupported}
                services={services}
                hasServices={hasServices}
                change={preview ? undefined : (next, path) => onEdit(index, next, path)}
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
