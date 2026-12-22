import type { FieldDefinition } from '@/lib/contentTypes';
import { isObject, scalarItem, type FieldValues } from '@/lib/fieldValues';
import { isBlockDesign } from '../../../../packages/visual/design';
import type { libraryLabels } from './LibraryLabels';

export type PageTemplate = { name: string; blocks: FieldValues[] };

// Built-in page layouts contain only editable blocks. Never insert demo service
// slugs into a real catalog or copy arbitrary private media from an upload list.
export function starterTemplates(
  field: FieldDefinition,
  theme: string,
  l: typeof libraryLabels.en,
  services: string[]
) {
  const studio = theme === 'studio';
  const hero = { type: 'hero', title: l.hero, text: l.intro };
  const featureLimit = field.block_types
    ?.find((item) => item.name === 'features')
    ?.children.find((child) => child.name === 'items')?.maxItems;
  const features = {
    type: 'features',
    title: l.process,
    items: l.steps.slice(0, featureLimit ?? l.steps.length).map((title) => ({ title })),
  };
  const text = {
    type: 'text',
    title: l.story,
    body: '<p>' + l.body + '</p>',
    _design: { font: 'serif', size: 18, padY: 16 },
  };
  const cta = { type: 'cta', title: l.cta, button: { label: l.read, url: '/blog' } };
  const story = { type: 'hero', title: l.story, text: l.body, _design: { font: 'serif' } };
  const catalog = { type: 'service_grid', title: l.services, services };
  const pages: PageTemplate[] = studio
    ? [
        { name: l.studio, blocks: [hero, catalog] },
        { name: l.story, blocks: [story] },
      ]
    : [
        { name: l.studio, blocks: [hero, features, cta] },
        { name: l.journal, blocks: [{ ...hero, title: l.journal }, text, cta] },
      ];
  const sections: PageTemplate[] = (studio ? [hero, catalog] : [hero, features, text, cta]).map(
    (block) => ({ name: block.title, blocks: [block] })
  );
  return { pages, sections };
}

// Stored layouts can outlive their schema. Recheck required children, types,
// design and collection limits against the current definition before insertion.
function matches(field: FieldDefinition, value: unknown): boolean {
  if (value == null) return !field.required;
  if (value === '' && ['date', 'datetime', 'select'].includes(field.type)) return !field.required;
  if (field.type === 'array' || field.type === 'blocks') {
    if (!Array.isArray(value) || (field.required && !value.length)) return false;
    if (field.maxItems != null && value.length > field.maxItems) return false;
    if (field.type === 'blocks') {
      return value.every((block) => {
        if (!isObject(block) || typeof block.type !== 'string') return false;
        const type = field.block_types?.find((item) => item.name === block.type);
        return (
          !!type &&
          (block._design === undefined || isBlockDesign(block._design)) &&
          matchesObject(type.children, block, true)
        );
      });
    }
    const item = scalarItem(field);
    return value.every((child) =>
      item ? matches(item, child) : matchesObject(field.item?.children ?? [], child)
    );
  }
  if (field.type === 'object') return matchesObject(field.children ?? [], value);
  if (field.type === 'boolean') return typeof value === 'boolean';
  if (field.type === 'number') return Number.isFinite(value);
  if (typeof value !== 'string' || (field.required && !value.trim())) return false;
  if (field.type === 'select') return !field.options || field.options.includes(value);
  if (field.type === 'date' || field.type === 'datetime') return Number.isFinite(Date.parse(value));
  return true;
}

function matchesObject(fields: FieldDefinition[], value: unknown, block = false) {
  return (
    isObject(value) &&
    Object.keys(value).every(
      (key) =>
        (block && (key === 'type' || key === '_design')) || fields.some((f) => f.name === key)
    ) &&
    fields.every((field) => matches(field, value[field.name]))
  );
}

export function compatible(field: FieldDefinition, blocks: FieldValues[], supported?: string[]) {
  return (
    blocks.length > 0 &&
    matches(field, blocks) &&
    blocks.every((block) => !supported || supported.includes(String(block.type)))
  );
}

export function readTemplates(key: string): PageTemplate[] {
  const stored: unknown = JSON.parse(localStorage.getItem(key) ?? '[]');
  if (
    !Array.isArray(stored) ||
    !stored.every(
      (item) =>
        isObject(item) &&
        Object.keys(item).every((key) => key === 'blocks' || key === 'name') &&
        typeof item.name === 'string' &&
        !!item.name.trim() &&
        item.name.length <= 100 &&
        Array.isArray(item.blocks) &&
        item.blocks.every((block: unknown) => isObject(block) && typeof block.type === 'string')
    )
  ) {
    throw Error('Invalid page templates');
  }
  return stored;
}
