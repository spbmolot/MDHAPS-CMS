'use client';

import { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import {
  ArrowDown,
  ArrowUp,
  ChevronDown,
  Copy,
  ExternalLink,
  GripVertical,
  LayoutGrid,
  Plus,
  Trash2,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { FieldDefinition } from '@/lib/contentTypes';
import { pageBlockLabels } from '@/lib/pageBlockLabels';
import type { BuilderRun } from '@/lib/builderPilot';
import {
  defaultValues,
  isObject,
  itemFields,
  scalarItem,
  type FieldErrors,
  type FieldValues,
} from '@/lib/fieldValues';
import { useI18n, useT } from '@/lib/i18n';
import { copyListItem } from '@/lib/blockIdentity';
import BlockLinks from '@/components/translation-center/BlockLinks';
import { visualLabels } from '@/components/visual/labels';
import { useAccess } from '@/lib/access';
import SectionLibrary from '@/components/SectionLibrary';
import { DiscussionTarget } from '@/components/editor-tools/Discussions';
import MediaPicker from '@/components/MediaPicker';
import RelationPicker, { RelationLanguage } from '@/components/RelationPicker';
import {
  badgePrimary,
  btnSm,
  btnSmSecondary,
  helpTextClass,
  inputClass,
  labelClass,
} from '@/components/ui';

const Editor = dynamic(() => import('@/components/Editor'), { ssr: false });
const VisualEditor = dynamic(() => import('@/components/visual/VisualEditor'), { ssr: false });

// A disabled fieldset covers native inputs, but not nested contenteditable areas.
export const ContentReadOnly = createContext(false);
export const BuilderTracking = createContext<BuilderRun | undefined>(undefined);

interface ContentFieldsProps {
  page?: boolean;
  startVisual?: boolean;
  language?: string;
  onApplyPage?: (changes: FieldValues) => void;
  fields: FieldDefinition[];
  values: FieldValues;
  onChange: (name: string, value: unknown, changedPath: string) => void;
  errors?: FieldErrors;
  prefix?: string;
  translation?: boolean;
  original?: FieldValues;
}

/** A new tab lets the admin enable the preset without losing the open draft. */
export function PageBlocksLink() {
  const t = useT();
  const { can } = useAccess();
  if (!can('content_types:manage')) return null;
  return (
    <Link
      href="/settings/content-types/page#page-blocks"
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline"
    >
      {t('builder.setup')}
      <ExternalLink aria-hidden className="h-3.5 w-3.5" />
    </Link>
  );
}

/** Form inputs for a content type's fields, rendered from its schema. */
export default function ContentFields({
  fields: schemaFields,
  values,
  onChange,
  errors = {},
  prefix = '',
  page = false,
  startVisual = false,
  language,
  onApplyPage,
  translation = false,
  original,
}: ContentFieldsProps) {
  const readOnly = useContext(ContentReadOnly);
  const { locale } = useI18n();
  const inheritedLanguage = useContext(RelationLanguage);
  const fields = useMemo(
    () =>
      page && !prefix ? schemaFields.map((field) => pageBlockLabels(field, locale)) : schemaFields,
    [schemaFields, page, prefix, locale]
  );
  const [visual, setVisual] = useState(startVisual && !readOnly);
  const [generation, setGeneration] = useState(0);
  const blocks =
    page &&
    !prefix &&
    !readOnly &&
    (values.blocks == null || (Array.isArray(values.blocks) && values.blocks.every(isObject)))
      ? fields.find((f) => f.name === 'blocks' && f.type === 'blocks')
      : undefined;
  return (
    <RelationLanguage.Provider value={language || inheritedLanguage}>
      {translation && original && !readOnly && (
        <BlockLinks fields={fields} original={original} values={values} onChange={onChange} />
      )}
      {blocks && (
        <>
          <button
            type="button"
            data-testid="open-visual-editor"
            aria-haspopup="dialog"
            className="inline-flex items-center gap-2 rounded-xl border border-primary/30 bg-primary/10 px-4 py-2.5 text-sm font-semibold text-primary transition hover:border-primary hover:bg-primary/15"
            onClick={() => setVisual(true)}
          >
            <LayoutGrid size={17} aria-hidden />
            {visualLabels[locale].name}
          </button>
          {visual && (
            <BuilderTracking.Provider value={undefined}>
              <VisualEditor
                field={blocks}
                fields={fields}
                values={values}
                original={original}
                language={language}
                onClose={() => setVisual(false)}
                onApply={(changes) => {
                  if (onApplyPage) onApplyPage(changes);
                  else
                    for (const [key, value] of Object.entries(changes)) onChange(key, value, key);
                  if ('blocks' in changes) setGeneration((n) => n + 1);
                  setVisual(false);
                }}
              />
            </BuilderTracking.Provider>
          )}
        </>
      )}
      {fields.map((field) => {
        const path = prefix + field.name;
        const id = `${translation ? 'translation' : 'field'}-${path}`;
        const value = values[field.name];
        const update = (next: unknown, changedPath = path) =>
          onChange(field.name, next, changedPath);
        const label = (
          <>
            {field.label}
            {field.required && <span className="text-danger"> *</span>}
          </>
        );
        const childProps = { field, path, value, update, translation, errors };
        const composite = ['object', 'array', 'blocks'].includes(field.type);
        return (
          <div key={field.name} data-field-path={path} className="min-w-0">
            <DiscussionTarget path={path} />
            {composite ? (
              <fieldset className="min-w-0">
                <legend className={labelClass}>{label}</legend>
                {field.type === 'object' ? (
                  <ObjectField {...childProps} />
                ) : (
                  <ListField key={field === blocks ? generation : 0} {...childProps} page={page} />
                )}
              </fieldset>
            ) : (
              <>
                <label htmlFor={id} className={labelClass}>
                  {label}
                </label>
                <FieldInput
                  id={id}
                  field={field}
                  value={value}
                  onChange={update}
                  invalid={!!errors[path]}
                />
              </>
            )}
            {errors[path] && (
              <p id={`${id}-error`} role="alert" className="mt-1.5 text-sm text-danger">
                {errors[path]}
              </p>
            )}
            {field.help_text && <p className={helpTextClass}>{field.help_text}</p>}
          </div>
        );
      })}
    </RelationLanguage.Provider>
  );
}

interface CompositeProps {
  field: FieldDefinition;
  path: string;
  value: unknown;
  update: (value: unknown, changedPath?: string) => void;
  translation: boolean;
  errors: FieldErrors;
}

function ObjectField({ field, path, value, update, translation, errors }: CompositeProps) {
  const t = useT();
  const children = field.children ?? [];
  const [removed, setRemoved] = useState<FieldValues>();
  if (!isObject(value)) {
    return (
      <div className="flex items-center gap-2">
        <button
          type="button"
          data-testid={`add-object-${path}`}
          className={btnSmSecondary}
          onClick={() => update(defaultValues(children))}
        >
          <Plus aria-hidden className="h-4 w-4" />
          {t('builder.add', { label: field.label })}
        </button>
        {removed && (
          <button type="button" className={btnSm} onClick={() => update(removed)}>
            {t('editor.undo')}
          </button>
        )}
      </div>
    );
  }
  return (
    <div className="space-y-3 border-s-2 border-primary/30 ps-3 sm:ps-4">
      <ContentFields
        fields={children}
        values={value}
        onChange={(name, next, changedPath) => update({ ...value, [name]: next }, changedPath)}
        errors={errors}
        prefix={path + '.'}
        translation={translation}
      />
      {!field.required && (
        <button
          type="button"
          data-testid={`remove-${path}`}
          className={`${btnSm} text-muted hover:bg-danger/10 hover:text-danger`}
          onClick={() => {
            setRemoved(value);
            update(null);
          }}
        >
          <Trash2 aria-hidden className="h-3.5 w-3.5" />
          {t('builder.remove', { label: field.label })}
        </button>
      )}
    </div>
  );
}

function ItemAction({
  icon: Icon,
  title,
  onClick,
  disabled,
  testId,
  danger = false,
}: {
  icon: LucideIcon;
  title: string;
  onClick: () => void;
  disabled?: boolean;
  testId: string;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={title}
      title={title}
      data-testid={testId}
      className={`rounded-md p-2 text-muted transition-colors focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-30 ${danger ? 'hover:bg-danger/10 hover:text-danger' : 'enabled:hover:bg-primary/10 enabled:hover:text-primary'}`}
    >
      <Icon aria-hidden className="h-4 w-4" />
    </button>
  );
}

/** React keys are transient. Content block identities persist across languages. */
function ListField({
  field,
  path,
  value,
  update,
  translation,
  errors,
  page,
}: CompositeProps & { page: boolean }) {
  const readOnly = useContext(ContentReadOnly);
  const pilot = useContext(BuilderTracking);
  const t = useT();
  const items: unknown[] = Array.isArray(value) ? value : [];
  const isBlocks = field.type === 'blocks';
  const scalar = scalarItem(field);
  const full = field.maxItems != null && items.length >= field.maxItems;
  const [keys, setKeys] = useState(() => items.map((_, index) => index));
  const counter = useRef(items.length);
  const [collapsed, setCollapsed] = useState<Set<number>>(() => new Set());
  const [removed, setRemoved] = useState<{ item: unknown; index: number }>();
  // Only the list that owns the dragged handle may accept the drop. Nested
  // lists and the rich text editor must never consume another list's item.
  const dragKey = useRef<number | null>(null);
  const [target, setTarget] = useState<number | null>(null);
  const stopDragging = () => {
    dragKey.current = null;
    setTarget(null);
  };
  const insert = (item: unknown, index = items.length, mode: 'new' | 'reuse' | 'undo' = 'new') => {
    const next = items.slice();
    const ids = keys.slice();
    const inserted = mode === 'undo' ? item : copyListItem(field, item);
    if (mode === 'reuse') pilot?.mark(inserted);
    next.splice(index, 0, inserted);
    ids.splice(index, 0, counter.current++);
    setKeys(ids);
    setRemoved(undefined);
    update(next);
  };
  const remove = (index: number) => {
    setRemoved({ item: items[index], index });
    setKeys(keys.filter((_, i) => i !== index));
    update(items.filter((_, i) => i !== index));
  };
  const move = (from: number, to: number) => {
    if (from < 0 || to < 0 || to >= items.length || from === to) return;
    const next = items.slice();
    const ids = keys.slice();
    next.splice(to, 0, ...next.splice(from, 1));
    ids.splice(to, 0, ...ids.splice(from, 1));
    setKeys(ids);
    update(next);
  };

  // Saving a collapsed draft must still reveal the input that needs attention.
  useEffect(() => {
    const invalidKeys = keys.filter((_, index) =>
      Object.keys(errors).some(
        (name) => name === `${path}.${index}` || name.startsWith(`${path}.${index}.`)
      )
    );
    if (invalidKeys.length) {
      setCollapsed((current) => new Set([...current].filter((key) => !invalidKeys.includes(key))));
    }
  }, [errors, keys, path]);

  return (
    <div className="min-w-0 space-y-3">
      {page && isBlocks && path === 'blocks' && (
        <SectionLibrary
          items={items}
          full={full}
          insert={(item) => insert(item, items.length, 'reuse')}
          readOnly={readOnly}
        />
      )}
      {items.map((raw, index) => {
        const key = keys[index];
        const item = isObject(raw) ? raw : {};
        const rowPath = `${path}.${index}`;
        const rowId = `${translation ? 'translation' : 'field'}-${rowPath}`;
        const children = itemFields(field, item);
        const block = field.block_types?.find((type) => type.name === item.type);
        const typeLabel = isBlocks ? (block?.label ?? String(item.type ?? '—')) : t('builder.item');
        const heading = scalar
          ? String(raw ?? '').replace(/<[^>]*>/g, ' ')
          : children
              ?.filter((child) => child.type === 'text')
              .map((child) => item[child.name])
              .find((text): text is string => typeof text === 'string' && !!text.trim());
        const label = `${typeLabel} ${index + 1}`;
        const dropHere = target === key && dragKey.current !== key;
        const closed = collapsed.has(key);
        const rowError = errors[rowPath] || (isBlocks && errors[rowPath + '.type']);
        const invalid =
          rowError || Object.keys(errors).some((name) => name.startsWith(rowPath + '.'));
        return (
          <div
            key={key}
            data-item-path={rowPath}
            onDragOverCapture={(event) => {
              if (dragKey.current === null) return;
              event.preventDefault();
              event.stopPropagation();
              event.dataTransfer.dropEffect = 'move';
              setTarget(key);
            }}
            onDropCapture={(event) => {
              if (dragKey.current === null) return;
              event.preventDefault();
              event.stopPropagation();
              const from = keys.indexOf(dragKey.current);
              stopDragging();
              move(from, index);
            }}
            className={`min-w-0 rounded-xl border bg-surface ${invalid ? 'border-danger' : 'border-border'} ${dropHere ? 'ring-2 ring-primary' : ''}`}
          >
            <div className="flex flex-wrap items-center justify-between gap-x-2 rounded-t-xl bg-surface-muted/60 px-2 py-2">
              {items.length > 1 && (
                <span
                  role="img"
                  draggable
                  data-testid={`drag-${rowPath}`}
                  title={t('builder.drag', { label })}
                  aria-label={t('builder.drag', { label })}
                  className="cursor-grab select-none rounded-md py-2 text-muted hover:text-primary active:cursor-grabbing"
                  onDragStart={(event) => {
                    event.stopPropagation();
                    dragKey.current = key;
                    event.dataTransfer.effectAllowed = 'move';
                    event.dataTransfer.setData('application/x-mdhaps-item', rowPath);
                    const header = event.currentTarget.parentElement;
                    if (header) event.dataTransfer.setDragImage(header, 8, 16);
                  }}
                  onDragEnd={stopDragging}
                >
                  <GripVertical aria-hidden className="pointer-events-none h-4 w-4" />
                </span>
              )}
              <button
                type="button"
                className="flex min-w-0 flex-1 basis-32 items-center gap-2 rounded-md px-1 py-1.5 text-start text-sm hover:text-primary focus-visible:ring-2 focus-visible:ring-ring"
                data-testid={`toggle-${rowPath}`}
                aria-expanded={!closed}
                onClick={() => {
                  const next = new Set(collapsed);
                  if (closed) next.delete(key);
                  else next.add(key);
                  setCollapsed(next);
                }}
              >
                <ChevronDown
                  aria-hidden
                  className={`h-4 w-4 shrink-0 transition-transform ${closed ? '-rotate-90 rtl:rotate-90' : ''}`}
                />
                <span className="text-xs tabular-nums text-muted">{index + 1}</span>
                <span className={`${badgePrimary} max-w-[65%]`}>
                  <span className="truncate">{typeLabel}</span>
                </span>
                <span className="truncate font-medium text-foreground">{heading}</span>
              </button>
              <div className="ms-auto flex items-center">
                <DiscussionTarget path={rowPath} />
                <ItemAction
                  icon={ArrowUp}
                  title={t('builder.moveUp', { label })}
                  testId={`move-up-${rowPath}`}
                  disabled={index === 0}
                  onClick={() => move(index, index - 1)}
                />
                <ItemAction
                  icon={ArrowDown}
                  title={t('builder.moveDown', { label })}
                  testId={`move-down-${rowPath}`}
                  disabled={index + 1 === items.length}
                  onClick={() => move(index, index + 1)}
                />
                <ItemAction
                  icon={Copy}
                  title={t('builder.duplicate', { label })}
                  testId={`duplicate-${rowPath}`}
                  disabled={full || (!children && !scalar)}
                  onClick={() => insert(raw, index + 1)}
                />
                <ItemAction
                  icon={Trash2}
                  title={t('builder.remove', { label })}
                  testId={`remove-${rowPath}`}
                  danger
                  onClick={() => remove(index)}
                />
              </div>
            </div>
            {!closed && (
              <div className="min-w-0 space-y-3 border-t border-border/60 p-2.5 sm:p-4">
                {scalar ? (
                  <div data-field-path={rowPath}>
                    <label htmlFor={rowId} className={labelClass}>
                      {field.label} {index + 1} <span className="text-danger">*</span>
                    </label>
                    <FieldInput
                      id={rowId}
                      field={scalar}
                      value={raw}
                      invalid={!!rowError}
                      onChange={(next) => {
                        const updated = items.slice();
                        updated[index] = next;
                        update(updated, rowPath);
                      }}
                    />
                  </div>
                ) : children && isObject(raw) ? (
                  <ContentFields
                    fields={children}
                    values={item}
                    onChange={(name, next, changedPath) => {
                      const updated = items.slice();
                      const changed = { ...item, [name]: next };
                      pilot?.edited(item, changed);
                      updated[index] = changed;
                      update(updated, changedPath);
                    }}
                    prefix={rowPath + '.'}
                    translation={translation}
                    errors={errors}
                  />
                ) : (
                  <p className="text-sm text-warning">{t('builder.unknown')}</p>
                )}
                {rowError && (
                  <p id={`${rowId}-error`} role="alert" className="text-sm text-danger">
                    {rowError}
                  </p>
                )}
              </div>
            )}
          </div>
        );
      })}

      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-dashed border-primary/30 bg-primary/[.03] p-3 sm:p-4">
        {isBlocks ? (
          <>
            <span className="mb-1 flex basis-full items-center gap-2 text-sm font-semibold text-foreground">
              <LayoutGrid size={16} aria-hidden className="text-primary" />
              {t('builder.addBlock')}
            </span>
            {field.block_types?.map((block) => (
              <button
                key={block.name}
                type="button"
                data-testid={`add-block-${path}-${block.name}`}
                aria-label={t('builder.add', { label: block.label })}
                disabled={full}
                className={`${btnSm} min-w-0 max-w-full border border-border bg-surface !py-2 text-primary shadow-sm enabled:hover:border-primary/50 enabled:hover:bg-primary/5`}
                onClick={() => insert({ type: block.name, ...defaultValues(block.children) })}
              >
                <Plus aria-hidden className="h-4 w-4 shrink-0" />
                <span className="truncate">{block.label}</span>
              </button>
            ))}
          </>
        ) : (
          <button
            type="button"
            className={btnSmSecondary}
            data-testid={`add-item-${path}`}
            disabled={full}
            onClick={() =>
              insert(
                scalar
                  ? defaultValues([scalar])[scalar.name]
                  : defaultValues(field.item?.children ?? [])
              )
            }
          >
            <Plus aria-hidden className="h-4 w-4" />
            {t('builder.addItem')}
          </button>
        )}
        {removed && (
          <button
            type="button"
            className={btnSm}
            disabled={full}
            onClick={() => insert(removed.item, removed.index, 'undo')}
          >
            {t('editor.undo')}
          </button>
        )}
        <span
          aria-live="polite"
          className="ms-auto whitespace-nowrap px-1 text-xs tabular-nums text-muted"
        >
          {items.length}
          {field.maxItems != null && ` / ${field.maxItems}`}
        </span>
      </div>
    </div>
  );
}

function FieldInput({
  id,
  field,
  value,
  onChange,
  invalid,
}: {
  id: string;
  field: FieldDefinition;
  value: unknown;
  onChange: (value: unknown) => void;
  invalid: boolean;
}) {
  const t = useT();
  const readOnly = useContext(ContentReadOnly);
  const attributes = {
    id,
    'aria-invalid': invalid || undefined,
    'aria-describedby': invalid ? `${id}-error` : undefined,
  };
  const text = value === undefined || value === null ? '' : String(value);
  const placeholder = field.placeholder ?? undefined;

  switch (field.type) {
    case 'textarea':
      return (
        <textarea
          {...attributes}
          rows={3}
          required={field.required}
          value={text}
          placeholder={placeholder}
          onChange={(e) => onChange(e.target.value)}
          className={`${inputClass} resize-y`}
        />
      );

    case 'richtext':
      return (
        <Editor
          readOnly={readOnly}
          id={id}
          label={field.label}
          invalid={invalid}
          content={text}
          onChange={onChange}
          placeholder={placeholder ?? t('fields.editorPlaceholder')}
        />
      );

    case 'number':
      return (
        <input
          {...attributes}
          type="number"
          step="any"
          required={field.required}
          value={text}
          placeholder={placeholder}
          onChange={(e) =>
            onChange(e.target.value === '' ? (field.required ? '' : null) : Number(e.target.value))
          }
          className={inputClass}
        />
      );

    case 'boolean':
      return (
        <input
          {...attributes}
          type="checkbox"
          checked={Boolean(value)}
          onChange={(e) => onChange(e.target.checked)}
          className="h-5 w-5 accent-primary"
        />
      );

    case 'date':
    case 'datetime':
      return (
        <input
          {...attributes}
          type={field.type === 'date' ? 'date' : 'datetime-local'}
          required={field.required}
          value={text}
          onChange={(e) =>
            onChange(e.target.value === '' && !field.required ? null : e.target.value)
          }
          className={inputClass}
        />
      );

    case 'select':
      return (
        <select
          {...attributes}
          required={field.required}
          value={text}
          onChange={(e) =>
            onChange(e.target.value === '' && !field.required ? null : e.target.value)
          }
          className={inputClass}
        >
          <option value="">—</option>
          {(field.options ?? []).map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
          {/* Keep a stored value that is no longer among the options */}
          {text && !(field.options ?? []).includes(text) && <option value={text}>{text}</option>}
        </select>
      );

    case 'image':
    case 'file':
      return (
        <MediaPicker
          id={id}
          invalid={invalid}
          kind={field.type}
          value={text}
          required={field.required}
          placeholder={placeholder}
          inputClass={inputClass}
          onChange={onChange}
        />
      );

    case 'relation':
      return (
        <RelationPicker
          id={id}
          type={field.relation_type}
          value={text}
          required={field.required}
          invalid={invalid}
          readOnly={readOnly}
          placeholder={
            placeholder ??
            t('fields.relationPlaceholder', { type: field.relation_type ?? t('fields.entry') })
          }
          onChange={onChange}
        />
      );

    case 'text':
    default:
      return (
        <input
          {...attributes}
          type="text"
          required={field.required}
          value={text}
          placeholder={placeholder}
          onChange={(e) => onChange(e.target.value)}
          className={
            field.name === 'title' && (id === 'field-title' || id === 'translation-title')
              ? inputClass + ' text-lg font-semibold'
              : inputClass
          }
        />
      );
  }
}
