import type { FieldDefinition, PluginManifest } from '@mdhaps/plugin-api';
import { describe, expect, it } from 'vitest';

import { parseManifest } from '../src/loader';

const base = { slug: 'layout', name: 'Layout', version: '1.0.0' };
const title: FieldDefinition = { name: 'title', type: 'text', label: 'Heading' };
const hero = { name: 'hero', label: 'Hero', children: [title] };
const sections: FieldDefinition = {
  name: 'sections',
  type: 'blocks',
  label: 'Sections',
  maxItems: 12,
  block_types: [hero],
};

function extension(field: unknown) {
  return parseManifest({ ...base, fields: { page: [field] } }, 'layout');
}

describe('composite fields in plugin manifests', () => {
  it('accepts lists of scalars with valid item options', () => {
    const field = { ...title, type: 'array', item: { type: 'select', options: ['blue', 'green'] } };
    expect(extension(field).fields?.page).toEqual([field]);
    expect(() => extension({ ...field, item: { type: 'select' } })).toThrow(/options/);
    expect(() => extension({ ...field, item: { type: 'array' } })).toThrow(/item/);
  });

  it('preserves the recursive definition for plugin types and extended fields', () => {
    const cards: FieldDefinition = {
      name: 'cards',
      type: 'array',
      label: 'Cards',
      item: {
        children: [
          { name: 'header', label: 'Header', type: 'object', children: [title] },
          sections,
        ],
      },
    };
    const manifest: PluginManifest = {
      ...base,
      contentTypes: [{ name: 'catalog', label: 'Catalog', fields: [cards] }],
      fields: { page: [sections] },
    };
    expect(parseManifest(manifest, base.slug)).toEqual(manifest);
  });

  it('counts composite fields only, up to four levels', () => {
    let group = sections;
    for (let i = 0; i < 3; i++) {
      group = {
        name: 'rows',
        type: 'array',
        label: 'Rows',
        item: { type: 'object', children: [group] },
      };
    }
    expect(extension(group).fields?.page).toEqual([group]);
    expect(() => extension({ ...group, item: { children: [group] } })).toThrow(/4 composite/);
  });

  it.each([
    [{ ...sections, maxItems: 0 }, 'maxItems'],
    [{ ...sections, block_types: [] }, 'block_types'],
    [{ ...sections, block_types: [hero, hero] }, 'duplicate block'],
    [
      { ...sections, block_types: [{ ...hero, children: [{ ...title, name: 'type' }] }] },
      'reserved',
    ],
    [{ ...title, type: 'object', children: [] }, 'children'],
    [{ ...title, type: 'array', item: { type: 'number', children: [title] } }, 'item'],
    [{ ...title, type: 'object', children: [title, title] }, 'duplicate field'],
    [{ ...title, type: 'object', children: [{ ...title, name: 'bad.path' }] }, 'path segment'],
    [{ ...title, type: 'array', item: { children: [{ ...title, type: 'select' }] } }, 'options'],
  ] as const)('rejects malformed definitions (%o)', (field, error) => {
    expect(() => extension(field)).toThrow(error);
  });
});
