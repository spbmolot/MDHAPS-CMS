import type { FieldDefinition } from './contentTypes';
import { isObject, itemFields, originalText, walkFields, type FieldValues } from './fieldValues';
import { matchBlocks } from '../../../packages/visual/block-matching';

// getRandomValues also works on development sites served over plain HTTP.
export function newBlockId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

/** Clone an insertion, never an undo or a translation. Ordinary array rows
 * may have a field named "type"; only a blocks schema assigns identities. */
export function copyListItem<T>(field: FieldDefinition, value: T): T {
  const copy = structuredClone(value);
  walkFields([field], { [field.name]: [copy] }, (part, items) => {
    if (part.type === 'blocks' && Array.isArray(items)) {
      for (const item of items) if (isObject(item)) item._block_id = newBlockId();
    }
  });
  return copy;
}

type BlockRow = {
  path: string;
  field: FieldDefinition;
  item: FieldValues;
  id?: string;
};

function rows(fields: FieldDefinition[], data: FieldValues) {
  const groups = new Map<string, unknown[]>();
  const blocks = new Map<string, BlockRow>();
  const ids = new Map<string, BlockRow>();
  walkFields(fields, data, (field, items, path) => {
    if (field.type !== 'blocks' || !Array.isArray(items)) return;
    groups.set(path, items);
    items.forEach((item, i) => {
      if (!isObject(item)) return;
      const id = typeof item._block_id === 'string' ? item._block_id : undefined;
      const entry = { path: path + '.' + i, item, id, field };
      blocks.set(entry.path, entry);
      if (id) ids.set(id, entry);
    });
  });
  return { groups, blocks, ids };
}

/** Match named blocks across containers. Legacy children must only be
 * inferred within their matched parent, never by a translated position. */
export function blockLinks(fields: FieldDefinition[], original: FieldValues, draft: FieldValues) {
  const source = rows(fields, original);
  const target = rows(fields, draft);
  const reserved = new Set(target.ids.keys());
  const links = new Map<string, BlockRow>();
  for (const [path, items] of target.groups) {
    let originalPath: string | undefined = path;
    for (let i = path.lastIndexOf('.'); i >= 0; i = path.lastIndexOf('.', i - 1)) {
      const parent = path.slice(0, i);
      if (target.blocks.has(parent)) {
        const match = links.get(parent);
        originalPath = match ? match.path + path.slice(i) : undefined;
        break;
      }
    }
    const candidates = originalPath ? source.groups.get(originalPath) : undefined;
    const matches = candidates ? matchBlocks(candidates, items, reserved) : [];
    items.forEach((_, i) => {
      const row = target.blocks.get(path + '.' + i);
      if (!row) return;
      const linked = row.id
        ? source.ids.get(row.id)
        : source.blocks.get(originalPath + '.' + matches[i]);
      if (!linked || row.item.type !== linked.item.type) return;
      links.set(row.path, linked);
      if (linked.id) reserved.add(linked.id);
    });
  }
  return {
    source: [...source.blocks.values()],
    translated: [...target.blocks.values()],
    links,
    reserved,
  };
}

/** Materialise only unambiguous links in a local draft before editing text
 * or reordering. Opening a translation does not save any remote changes. */
export function linkedDraft(fields: FieldDefinition[], original: FieldValues, draft: FieldValues) {
  const copy = structuredClone(draft);
  const { links, translated } = blockLinks(fields, original, copy);
  for (const row of translated) {
    const id = links.get(row.path)?.id;
    if (!row.id && id) row.item._block_id = id;
  }
  return copy;
}

export function changeLink(
  fields: FieldDefinition[],
  draft: FieldValues,
  path: string,
  id: string
) {
  const copy = structuredClone(draft);
  const row = rows(fields, copy).blocks.get(path);
  if (row) row.item._block_id = id;
  return copy;
}

export function describeBlock({ path, field, item }: BlockRow) {
  const ordinal = path
    .split('.')
    .filter((key) => /^\d+$/.test(key))
    .map((key) => +key + 1)
    .join('.');
  const title =
    field.block_types?.find((variant) => variant.name === item.type)?.label ?? item.type;
  const text = originalText(itemFields(field, item) ?? [], item)[0]?.text.replace(/\s+/g, ' ');
  return [ordinal, title, text && text.slice(0, 100)].filter(Boolean).join(' · ');
}

// The editorial inbox compares saved source snapshots locally. Mirror the
// API's same_translation_fields, including legacy snapshots without IDs.
export function sameSourceField(name: string, before: unknown, after: unknown) {
  if (before === after) return true;
  const typed = (v: unknown) => isObject(v) && typeof v.type === 'string';
  function identity(v: unknown) {
    return isObject(v) && typed(v) && typeof v._block_id === 'string' ? v._block_id : undefined;
  }
  function ids(value: unknown) {
    const found = new Set<string>();
    function visit(v: unknown) {
      if (Array.isArray(v)) {
        for (const item of v) {
          const id = identity(item);
          if (id) found.add(id);
          visit(item);
        }
      } else if (isObject(v)) {
        for (const key of Object.keys(v)) if (key !== '_design' || !typed(v)) visit(v[key]);
      }
    }
    visit(value);
    return found;
  }
  const left = ids(before);
  const right = ids(after);
  const sectionIds = [...left].every((id) => right.has(id))
    ? left
    : [...right].every((id) => left.has(id))
      ? right
      : new Set([...left, ...right]);
  function project(value: unknown) {
    const sections = new Map<string, unknown>();
    function clean(v: unknown, blocks = false): unknown {
      if (Array.isArray(v)) {
        const items: unknown[] = [];
        for (const item of v) {
          const id = identity(item);
          if (id && sectionIds.has(id)) sections.set(id, clean(item));
          else items.push(clean(item));
        }
        return blocks && items.every(typed)
          ? items.map((row) => JSON.stringify(row)).sort()
          : items;
      }
      if (!isObject(v)) return v;
      const keys = Object.keys(v).filter(
        (key) => !typed(v) || !['_block_id', '_design'].includes(key)
      );
      return Object.fromEntries(keys.sort().map((key) => [key, clean(v[key], key === 'blocks')]));
    }
    const tree = clean(value, name === 'blocks');
    return JSON.stringify([
      tree,
      [...sections.keys()].sort().map((key) => [key, sections.get(key)]),
    ]);
  }
  return project(before) === project(after);
}
