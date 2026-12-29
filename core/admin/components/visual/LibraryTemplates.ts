import type { FieldDefinition } from '@/lib/contentTypes';
import { isObject, scalarItem, type FieldValues } from '../../lib/fieldValues';
import { isBlockDesign, type BlockDesign } from '../../../../packages/visual/design';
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
  const copy = l.catalog;
  const prices = new Intl.NumberFormat(l.language, {
    style: 'currency',
    currency: 'EUR',
    maximumFractionDigits: 0,
  });
  const cover: BlockDesign = {
    background: '#E5F2EE',
    color: '#143D39',
    padX: 48,
    padY: 72,
    radius: 24,
    headingSize: 52,
    tablet: { padX: 32, padY: 44, headingSize: 40 },
    mobile: { padX: 20, padY: 32, radius: 14, headingSize: 32 },
  };
  const cards: BlockDesign = {
    columns: 3,
    gap: 28,
    tablet: { columns: 1, gap: 20 },
    mobile: { gap: 16 },
  };
  function list(type: string, title: string, entries: [string, string][], design: BlockDesign) {
    const limit = field.block_types
      ?.find((block) => block.name === type)
      ?.children.find((child) => child.name === 'items')?.maxItems;
    const items = entries.slice(0, limit ?? entries.length).map(([title, text], i) => ({
      title,
      text,
      ...(type === 'pricing' && { price: prices.format([90, 450, 1200][i]) }),
    }));
    return { type, title, items, _design: design };
  }
  const room = { type: 'hero', title: copy.hero[0], text: copy.hero[1], _design: cover };
  const steps = list('steps', copy.steps, copy.process, cards);
  const pricing = list('pricing', copy.pricing, copy.plans, {
    ...cards,
    background: '#F8F4E9',
    color: '#3D3527',
    gap: 16,
    radius: 20,
    padX: 32,
    padY: 40,
    mobile: { gap: 12, padX: 16, padY: 24 },
  });
  const faq = list('faq', copy.faq, copy.questions, { padY: 24, mobile: { padY: 12 } });
  const stats = list('stats', copy.stats, copy.metrics, {
    columns: 3,
    gap: 32,
    tablet: { gap: 16 },
    mobile: { columns: 1, gap: 20 },
  });
  const quote = {
    type: 'quote',
    title: copy.quote[0],
    text: copy.quote[1],
    _design: {
      background: '#144A44',
      color: '#F4FCF7',
      font: 'serif',
      padX: 52,
      padY: 48,
      radius: 20,
      tablet: { padX: 32, padY: 36 },
      mobile: { padX: 20, padY: 24, radius: 12 },
    } satisfies BlockDesign,
  };
  const detail = {
    type: 'text',
    title: copy.detail[0],
    body: '<p>' + copy.detail[1] + '</p>',
    _design: { size: 20, padY: 28, mobile: { size: 17, padY: 16 } },
  };
  const study = {
    ...story,
    _design: { ...cover, background: '#F8F4E9', color: '#3D3527', font: 'serif' },
  };
  const more = {
    ...cta,
    title: l.journal,
    text: l.cta,
    _design: { align: 'center', padY: 40, mobile: { padY: 24 } },
  };
  // Both new pages work without relation targets, including a Studio site
  // with an empty service catalog. Only the explicit grid uses fetched slugs.
  pages.push(
    {
      name: copy.service,
      blocks: studio ? [room, steps, pricing, faq] : [room, steps, pricing, faq, more],
    },
    { name: copy.study, blocks: studio ? [study, stats, quote] : [study, stats, detail, quote] }
  );
  const variants = studio
    ? [{ ...catalog, title: copy.service, _design: cards }]
    : [list('features', copy.steps, copy.process, cards), detail, more];
  sections.push(
    ...[stats, steps, pricing, faq, quote, room, ...variants].map((block) => ({
      name: block.type === 'quote' ? copy.architect : block.title,
      blocks: [block],
    }))
  );
  return { pages, sections };
}

type Labels = typeof libraryLabels.en;

export function typeTitle(field: FieldDefinition, kind: string, labels: Labels) {
  const tags = labels.catalog.types;
  return Object.hasOwn(tags, kind)
    ? tags[kind as keyof typeof tags]
    : (field.block_types?.find((item) => item.name === kind)?.label ?? kind);
}

// Give variants their own stable IDs before applying search and compatibility
// filters. Older templates retain their original page index or block name.
export function sectionIds(sections: PageTemplate[]) {
  const counts = new Map<string, number>();
  return sections.map(({ blocks }) => {
    const type = String(blocks[0].type);
    const index = counts.get(type) ?? 0;
    counts.set(type, index + 1);
    return 'section-' + type + (index ? '-' + index : '');
  });
}

export function containsTemplate(
  item: PageTemplate,
  query: string,
  field: FieldDefinition,
  labels: Labels,
  contentLabels: Labels = labels
) {
  const normalize = (s: string) => s.normalize('NFKC').toLowerCase();
  const term = normalize(query.trim());
  if (!term) return true;
  const parts: string[] = [item.name];
  function copy(row: FieldValues) {
    for (const key of ['title', 'text', 'label', 'price', 'eyebrow', 'body']) {
      const value = row[key];
      if (typeof value === 'string')
        parts.push(key === 'body' ? value.replace(/<[^<>]*>/g, ' ') : value);
    }
  }
  function visit(block: FieldValues, depth: number) {
    const type = String(block.type);
    parts.push(type, typeTitle(field, type, labels), typeTitle(field, type, contentLabels));
    copy(block);
    if (isObject(block.button)) copy(block.button);
    if (Array.isArray(block.items)) block.items.filter(isObject).forEach(copy);
    if (depth < 2 && block.type === 'container' && Array.isArray(block.blocks))
      block.blocks.filter(isObject).forEach((child) => visit(child, depth + 1));
  }
  item.blocks.forEach((block) => visit(block, 0));
  const content = normalize(parts.join(' '));
  return term.split(/\s+/).every((word) => content.includes(word));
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
          (block._block_id === undefined ||
            (typeof block._block_id === 'string' && /^[0-9a-f]{32}$/.test(block._block_id))) &&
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
        (block && (key === 'type' || key === '_design' || key === '_block_id')) ||
        fields.some((f) => f.name === key)
    ) &&
    fields.every((field) => matches(field, value[field.name]))
  );
}

export function compatible(field: FieldDefinition, blocks: FieldValues[], supported?: string[]) {
  function accepted(items: unknown[], depth: number): boolean {
    return (
      items.length > 0 &&
      (!depth || items.length <= 12) &&
      items.every((block) => {
        if (
          !isObject(block) ||
          typeof block.type !== 'string' ||
          (supported && !supported.includes(block.type))
        )
          return false;
        if (depth && ['hero', 'service_grid'].includes(block.type)) return false;
        if (block.type !== 'container') return true;
        return depth < 2 && Array.isArray(block.blocks) && accepted(block.blocks, depth + 1);
      })
    );
  }
  return accepted(blocks, 0) && matches(field, blocks);
}

export function readTemplates(
  key: string,
  storage: Pick<Storage, 'getItem'> = localStorage
): PageTemplate[] {
  const stored: unknown = JSON.parse(storage.getItem(key) ?? '[]');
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
