import type { FieldDefinition } from '@/lib/contentTypes';
import { isObject, type FieldValues } from '@/lib/fieldValues';

export function nested(field: FieldDefinition) {
  return field.block_types
    ?.find((b) => b.name === 'container')
    ?.children.find((f) => f.name === 'blocks' && f.type === 'blocks');
}

export function fieldAt(field: FieldDefinition, scope: number[]) {
  let level: FieldDefinition | undefined = field;
  for (let i = 0; i < scope.length; i++) level = level && nested(level);
  return level;
}

export function blocksAt(root: FieldValues[], scope: number[]): FieldValues[] {
  let level = root;
  for (const index of scope) {
    const parent = level[index];
    if (parent?.type !== 'container' || !Array.isArray(parent.blocks)) return [];
    level = parent.blocks;
  }
  return level;
}

export function replaceAt(
  root: FieldValues[],
  scope: number[],
  list: FieldValues[]
): FieldValues[] {
  if (!scope.length) return list;
  const [index, ...rest] = scope;
  const parent = root[index];
  if (parent?.type !== 'container') return root;
  const copy = root.slice();
  copy[index] = { ...parent, blocks: replaceAt(blocksAt(root, [index]), rest, list) };
  return copy;
}

// A partly filled block may still be moved. Check structural compatibility here,
// leaving required fields and publication validation to the form and API.
export function accepts(
  field: FieldDefinition | undefined,
  item: FieldValues,
  supported?: string[]
): boolean {
  const variant = field?.block_types?.find((b) => b.name === item.type);
  if (!variant || (supported && !supported.includes(variant.name))) return false;
  if (item.type !== 'container') return true;
  const children = nested(field!);
  const list = item.blocks ?? [];
  return (
    !!children &&
    Array.isArray(list) &&
    list.length <= (children.maxItems ?? 12) &&
    list.every((v) => isObject(v) && accepts(children, v, supported))
  );
}

export function transfer(
  root: FieldValues[],
  field: FieldDefinition,
  from: number[],
  parent: number[],
  gap: number,
  supported?: string[]
) {
  if (!from.length || from.every((n, i) => parent[i] === n)) return;
  const source = from.slice(0, -1);
  const i = from[from.length - 1];
  const before = blocksAt(root, source);
  const target = blocksAt(root, parent);
  const schema = fieldAt(field, parent);
  const item = before[i];
  if (!item || gap < 0 || gap > target.length || !schema) return;
  if (source.join('.') === parent.join('.')) {
    const active = gap > i ? gap - 1 : gap;
    if (active === i) return;
    const moved = before.slice();
    moved.splice(i, 1);
    moved.splice(active, 0, item);
    return { blocks: replaceAt(root, source, moved), scope: parent, active };
  }
  if (
    parent.length &&
    blocksAt(root, parent.slice(0, -1))[parent[parent.length - 1]]?.type !== 'container'
  )
    return;
  if (target.length >= (schema.maxItems ?? Infinity) || !accepts(schema, item, supported)) return;
  const adjusted = parent.slice();
  if (source.every((n, k) => n === parent[k]) && parent[source.length] > i)
    adjusted[source.length]--;
  const removed = replaceAt(
    root,
    source,
    before.filter((_, index) => index !== i)
  );
  const moved = blocksAt(removed, adjusted).slice();
  moved.splice(gap, 0, item);
  return { blocks: replaceAt(removed, adjusted, moved), scope: adjusted, active: gap };
}
