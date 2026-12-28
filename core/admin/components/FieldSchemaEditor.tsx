'use client';

import { ChevronDown, ChevronUp, Layers, Plus, Trash2 } from 'lucide-react';
import type { BlockDefinition, FieldDefinition, FieldType, ScalarItem } from '@/lib/contentTypes';
import { pageBlockLabels } from '@/lib/pageBlockLabels';
import { useI18n, useT, type I18nKey, type TFunction } from '@/lib/i18n';
import { badgePrimary, btnSmSecondary, inputSmClass } from '@/components/ui';
import preset from '../../../examples/page-builder/content-types.json';
import studio from '../../../examples/studio/site.json';

const MAX_DEPTH = 4;
const types: Record<FieldType, I18nKey> = {
  text: 'contentTypeEdit.typeText',
  textarea: 'contentTypeEdit.typeTextarea',
  richtext: 'contentTypeEdit.typeRichtext',
  number: 'contentTypeEdit.typeNumber',
  boolean: 'contentTypeEdit.typeBoolean',
  date: 'contentTypeEdit.typeDate',
  datetime: 'contentTypeEdit.typeDatetime',
  image: 'contentTypeEdit.typeImage',
  file: 'contentTypeEdit.typeFile',
  select: 'contentTypeEdit.typeSelect',
  relation: 'contentTypeEdit.typeRelation',
  object: 'contentTypeEdit.typeObject',
  array: 'contentTypeEdit.typeArray',
  blocks: 'contentTypeEdit.typeBlocks',
};

const labelStyle = 'block text-xs font-medium text-muted mb-1.5';
const iconStyle =
  'rounded p-1.5 text-muted hover:bg-foreground/5 hover:text-foreground disabled:opacity-30';
const emptyField = (): FieldDefinition => ({ name: '', label: '', type: 'text', required: false });
const emptyBlock = (): BlockDefinition => ({ name: '', label: '', children: [emptyField()] });
const composite = (type: string) => ['object', 'array', 'blocks'].includes(type);

function changeType(previous: FieldDefinition, type: FieldType): FieldDefinition {
  const { name, label, required, placeholder, help_text } = previous;
  const field: FieldDefinition = { name, label, required, type, placeholder, help_text };
  const children = previous.children ?? previous.item?.children ?? [emptyField()];
  if (type === 'object') field.children = children;
  if (type === 'array') field.item = { type: 'object', children };
  if (type === 'blocks') field.block_types = [emptyBlock()];
  return field;
}

function checkDuplicates(values: string[], t: TFunction) {
  const duplicates = values.filter((v, i) => values.indexOf(v) !== i);
  if (duplicates.length) {
    throw new Error(
      t('contentTypeEdit.duplicateFieldNames', { names: [...new Set(duplicates)].join(', ') })
    );
  }
}

/** Normalize all levels without losing defaults or metadata from imported schemas. */
export function prepareFields(fields: FieldDefinition[], t: TFunction): FieldDefinition[] {
  checkDuplicates(
    fields.map((field) => field.name.trim()),
    t
  );
  return fields.map((field) => {
    const result = { ...field, name: field.name.trim(), label: field.label.trim() };
    const select =
      field.type === 'select' ? field : field.item?.type === 'select' ? field.item : undefined;
    if (select) {
      const options = (select.options ?? []).map((v) => v.trim()).filter(Boolean);
      if (!options.length) {
        throw new Error(t('contentTypeEdit.selectOptionsRequired', { field: result.label }));
      }
      const duplicates = options.filter((v, i) => options.indexOf(v) !== i);
      if (duplicates.length) {
        throw new Error(
          t('contentTypeEdit.duplicateSelectOptions', {
            field: result.label,
            options: [...new Set(duplicates)].join(', '),
          })
        );
      }
      if (field.item?.type === 'select') result.item = { type: 'select', options };
      else result.options = options;
    }
    if (field.children) result.children = prepareFields(field.children, t);
    if (field.item?.children)
      result.item = { ...field.item, children: prepareFields(field.item.children, t) };
    if (field.block_types) {
      checkDuplicates(
        field.block_types.map((block) => block.name),
        t
      );
      result.block_types = field.block_types.map((block) => ({
        ...block,
        label: block.label.trim(),
        children: prepareFields(block.children, t),
      }));
    }
    return result;
  });
}

function Names({
  entry,
  update,
  inBlock = false,
}: {
  entry: { name: string; label: string };
  update: (patch: Partial<{ name: string; label: string }>) => void;
  inBlock?: boolean;
}) {
  const t = useT();
  return (
    <>
      <label className="min-w-0">
        <span className={labelStyle}>{t('contentTypeEdit.fieldName')}</span>
        <input
          required
          maxLength={100}
          pattern={inBlock ? '(?!type$)[a-z][a-z0-9_]*' : '[a-z][a-z0-9_]*'}
          value={entry.name}
          onChange={(e) => update({ name: e.target.value.toLowerCase() })}
          className={inputSmClass}
          placeholder={t('contentTypeEdit.fieldNamePlaceholder')}
        />
      </label>
      <label className="min-w-0">
        <span className={labelStyle}>{t('contentTypeEdit.fieldLabel')}</span>
        <input
          required
          maxLength={200}
          pattern=".*\S.*"
          value={entry.label}
          onChange={(e) => update({ label: e.target.value })}
          className={inputSmClass}
          placeholder={t('contentTypeEdit.fieldLabelPlaceholder')}
        />
      </label>
    </>
  );
}

function BlockTypes({
  blocks,
  depth,
  onChange,
}: {
  blocks: BlockDefinition[];
  depth: number;
  onChange: (blocks: BlockDefinition[]) => void;
}) {
  const t = useT();
  return (
    <div className="space-y-2">
      {blocks.map((block, index) => {
        const update = (patch: Partial<BlockDefinition>) =>
          onChange(blocks.map((b, i) => (i === index ? { ...b, ...patch } : b)));
        return (
          <details
            key={index}
            className="rounded-lg border border-border bg-surface"
            open={blocks.length === 1}
          >
            <summary className="cursor-pointer px-3 py-3 text-sm font-medium">
              {block.label || t('contentTypeEdit.blockName')}
              <span className="ms-2 font-mono text-xs text-muted">{block.name}</span>
              <span className="float-end text-xs text-muted">
                {block.children.length} · {t('contentTypeEdit.fields')}
              </span>
            </summary>
            <div className="space-y-3 border-t border-border p-3">
              <div className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
                <Names entry={block} update={update} />
                <button
                  type="button"
                  className={`${iconStyle} text-danger`}
                  aria-label={t('contentTypeEdit.remove')}
                  disabled={blocks.length === 1}
                  onClick={() => onChange(blocks.filter((_, i) => i !== index))}
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
              <FieldList
                fields={block.children}
                depth={depth}
                inBlock
                onChange={(children) => update({ children })}
              />
            </div>
          </details>
        );
      })}
      <button
        type="button"
        className={btnSmSecondary}
        onClick={(e) => {
          const container = e.currentTarget.parentElement;
          onChange([...blocks, emptyBlock()]);
          requestAnimationFrame(() => {
            const last = container?.querySelector<HTMLDetailsElement>(
              ':scope > details:last-of-type'
            );
            if (last) {
              last.open = true;
              last.querySelector('input')?.focus();
            }
          });
        }}
      >
        <Plus className="h-4 w-4" />
        {t('contentTypeEdit.addVariant')}
      </button>
    </div>
  );
}

interface ListProps {
  fields: FieldDefinition[];
  onChange: (next: FieldDefinition[]) => void;
  depth?: number;
  inBlock?: boolean;
}

function FieldList({ fields, onChange, depth = 0, inBlock }: ListProps) {
  const t = useT();
  return (
    <div className="space-y-3">
      {fields.map((field, index) => {
        const update = (patch: Partial<FieldDefinition>) =>
          onChange(fields.map((f, i) => (i === index ? { ...f, ...patch } : f)));
        const scalar = field.item?.type && field.item.type !== 'object' ? field.item : undefined;
        const settings = scalar ?? field;
        function updateSettings(patch: Pick<ScalarItem, 'options' | 'relation_type'>) {
          if (scalar) update({ item: { ...scalar, ...patch } });
          else update(patch);
        }
        const move = (to: number) => {
          const next = [...fields];
          [next[index], next[to]] = [next[to], next[index]];
          onChange(next);
        };
        return (
          <fieldset
            key={index}
            className="min-w-0 space-y-3 rounded-lg border border-border bg-surface-muted/50 p-2 sm:p-3"
          >
            <div className="flex flex-wrap items-center gap-1">
              <span className={badgePrimary}>{index + 1}</span>
              <label className="ms-2 inline-flex items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={!!field.required}
                  onChange={(e) => update({ required: e.target.checked })}
                  className="accent-primary"
                />
                {t('contentTypeEdit.required')}
              </label>
              <div className="ms-auto flex">
                <button
                  type="button"
                  disabled={!index}
                  className={iconStyle}
                  aria-label={t('contentTypeEdit.moveUp')}
                  onClick={() => move(index - 1)}
                >
                  <ChevronUp className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  disabled={index === fields.length - 1}
                  className={iconStyle}
                  aria-label={t('contentTypeEdit.moveDown')}
                  onClick={() => move(index + 1)}
                >
                  <ChevronDown className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  disabled={depth > 0 && fields.length === 1}
                  className={`${iconStyle} text-danger`}
                  aria-label={t('contentTypeEdit.remove')}
                  onClick={() => onChange(fields.filter((_, i) => i !== index))}
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
            <div className="grid min-w-0 gap-3 sm:grid-cols-[repeat(auto-fit,minmax(min(100%,9rem),1fr))]">
              <Names entry={field} update={update} inBlock={inBlock} />
              <label className="min-w-0">
                <span className={labelStyle}>{t('contentTypeEdit.fieldType')}</span>
                <select
                  aria-label={t('contentTypeEdit.typeAria')}
                  className={inputSmClass}
                  value={field.type}
                  onChange={(e) =>
                    onChange(
                      fields.map((f, i) =>
                        i === index ? changeType(field, e.target.value as FieldType) : f
                      )
                    )
                  }
                >
                  {Object.entries(types)
                    .filter(([type]) => depth < MAX_DEPTH || !composite(type))
                    .map(([type, key]) => (
                      <option key={type} value={type}>
                        {t(key)}
                      </option>
                    ))}
                </select>
              </label>
              {field.type === 'array' && (
                <label className="min-w-0">
                  <span className={labelStyle}>{t('contentTypeEdit.itemType')}</span>
                  <select
                    className={inputSmClass}
                    value={field.item?.type ?? 'object'}
                    onChange={(e) => {
                      const type = e.target.value as ScalarItem['type'] | 'object';
                      update({
                        item: type === 'object' ? { type, children: [emptyField()] } : { type },
                        default: undefined,
                      });
                    }}
                  >
                    {Object.entries(types)
                      .filter(([type]) => type === 'object' || !composite(type))
                      .map(([type, key]) => (
                        <option key={type} value={type}>
                          {t(key)}
                        </option>
                      ))}
                  </select>
                </label>
              )}
              {(field.type === 'array' || field.type === 'blocks') && (
                <label className="min-w-0">
                  <span className={labelStyle}>{t('contentTypeEdit.maxItems')}</span>
                  <input
                    className={inputSmClass}
                    min={1}
                    step={1}
                    type="number"
                    value={field.maxItems ?? ''}
                    onChange={(e) =>
                      update({ maxItems: e.target.value ? Number(e.target.value) : null })
                    }
                  />
                </label>
              )}
            </div>
            {settings.type === 'select' && (
              <label className="block">
                <span className={labelStyle}>{t('contentTypeEdit.selectOptions')}</span>
                <textarea
                  required
                  rows={3}
                  className={inputSmClass}
                  placeholder={t('contentTypeEdit.selectOptionsPlaceholder')}
                  value={settings.options?.join('\n') ?? ''}
                  onChange={(e) => updateSettings({ options: e.target.value.split('\n') })}
                />
                <span className="text-xs text-muted">{t('contentTypeEdit.selectOptionsHelp')}</span>
              </label>
            )}
            {settings.type === 'relation' && (
              <label className="block">
                <span className={labelStyle}>{t('contentTypeEdit.relationType')}</span>
                <input
                  className={inputSmClass}
                  pattern="[a-z][a-z0-9_]*"
                  value={settings.relation_type ?? ''}
                  placeholder={t('contentTypeEdit.relationTypePlaceholder')}
                  onChange={(e) =>
                    updateSettings({ relation_type: e.target.value.toLowerCase() || null })
                  }
                />
                <span className="text-xs text-muted">{t('contentTypeEdit.relationTypeHelp')}</span>
              </label>
            )}
            {(field.children || field.item?.children) && (
              <div className="border-s-2 border-primary/30 ps-2 sm:ps-3">
                <FieldList
                  fields={field.children ?? field.item?.children ?? []}
                  depth={depth + 1}
                  onChange={(children) =>
                    update(
                      field.type === 'array' ? { item: { type: 'object', children } } : { children }
                    )
                  }
                />
              </div>
            )}
            {field.block_types && (
              <BlockTypes
                blocks={field.block_types}
                depth={depth + 1}
                onChange={(block_types) => update({ block_types })}
              />
            )}
          </fieldset>
        );
      })}
      <button
        type="button"
        className={btnSmSecondary}
        onClick={() => onChange([...fields, emptyField()])}
      >
        <Plus className="h-4 w-4" />
        {t('contentTypeEdit.addField')}
      </button>
    </div>
  );
}

export default function FieldSchemaEditor({
  fields,
  onChange,
  offerPreset,
}: ListProps & { offerPreset: boolean }) {
  const { locale, t } = useI18n();
  const current = fields.find((field) => field.name === 'blocks');
  // Nested fields differ between themes. The Studio schema must never offer
  // galleries, calls to action or rich text inside its containers.
  const page = current?.block_types?.some((type) => type.name === 'service_grid')
    ? studio.types.page
    : preset.page;
  const blocks = page.fields.find((f) => f.name === 'blocks') as FieldDefinition;
  const missing = blocks.block_types!.filter(
    (variant) =>
      ['stats', 'faq', 'quote', 'steps', 'pricing', 'container'].includes(variant.name) &&
      !current?.block_types?.some((block) => block.name === variant.name)
  );
  function applyPreset() {
    if (current) {
      // Existing schemas may have custom ordering and labels, including a final CTA.
      const variants = [...(current.block_types ?? []), ...missing];
      onChange(
        fields.map((field) => (field === current ? { ...field, block_types: variants } : field))
      );
      return;
    }
    onChange([
      ...fields.map((f) =>
        f.name === 'body' && f.type === 'richtext' ? { ...f, required: false } : f
      ),
      blocks,
    ]);
  }

  return (
    <div
      id="page-blocks"
      className="scroll-mt-16 space-y-4"
      onInvalidCapture={(e) => {
        let parent = (e.target as Element).closest('details');
        while (parent) {
          parent.open = true;
          parent = parent.parentElement?.closest('details') ?? null;
        }
      }}
    >
      <h2 className="text-lg font-semibold">{t('contentTypeEdit.fields')}</h2>
      {offerPreset && (!current || (current.type === 'blocks' && missing.length > 0)) && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-primary/25 bg-primary/5 p-4">
          <p className="max-w-lg text-sm text-foreground">
            {current ? (
              <>
                {t('contentTypeEdit.extendPresetHint')}{' '}
                <span className="block font-medium">
                  {pageBlockLabels({ ...blocks, block_types: missing }, locale)
                    .block_types?.map((block) => block.label)
                    .join(' · ')}
                </span>
              </>
            ) : (
              t('contentTypeEdit.presetHint')
            )}
          </p>
          <button
            type="button"
            data-testid="apply-page-blocks"
            className={btnSmSecondary}
            onClick={applyPreset}
          >
            <Layers className="h-4 w-4" />
            {t(current ? 'contentTypeEdit.extendPreset' : 'contentTypeEdit.preset')}
          </button>
        </div>
      )}
      {!fields.length && <p className="text-sm text-muted">{t('contentTypeEdit.noFields')}</p>}
      <FieldList fields={fields} onChange={onChange} />
    </div>
  );
}
