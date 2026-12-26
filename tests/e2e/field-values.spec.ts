import { expect, test } from '@playwright/test';

import type { FieldDefinition } from '../../core/admin/lib/contentTypes';
import {
  applyTranslation,
  clearFieldErrors,
  defaultValues,
  originalText,
  requiredErrors,
  translationText,
} from '../../core/admin/lib/fieldValues';

// These form-state checks use the same TypeScript test runner as the browser suite.
// The AI boundary is exercised locally, without calling an external translation service.
test('translation text preserves inline tokens without quoted HTML attributes', () => {
  const fields: FieldDefinition[] = [{ name: 'body', label: 'Body', type: 'richtext' }];
  const body =
    '<p><span title="x < 5 and y > 2">{na</span><!-- 9 {hidden} -->me}</p><p>1<b>2</b></p>';
  expect(originalText(fields, { body })).toEqual([
    { path: 'body', label: 'Body', text: '{name}  12' },
  ]);
});

const blocks: FieldDefinition = {
  name: 'blocks',
  type: 'blocks',
  label: 'Page blocks',
  required: true,
  block_types: [
    {
      name: 'hero',
      label: 'Hero',
      children: [
        { name: 'title', label: 'Title', type: 'text', required: true },
        { name: 'cover', label: 'Cover', type: 'image' },
        { name: 'external', label: 'External', type: 'text' },
        {
          name: 'buttons',
          label: 'Buttons',
          type: 'array',
          default: [{ label: 'Read', url: '/blog' }],
          item: {
            children: [
              { name: 'label', label: 'Label', type: 'text', required: true },
              { name: 'url', label: 'URL', type: 'text' },
              { name: 'href', label: 'Href', type: 'text' },
            ],
          },
        },
        {
          name: 'options',
          label: 'Options',
          type: 'object',
          required: true,
          children: [
            { name: 'wide', label: 'Wide', type: 'boolean', required: true },
            { name: 'order', label: 'Order', type: 'number', default: 0 },
          ],
        },
      ],
    },
  ],
};

test('a new card owns its defaults and validation follows nested indices', () => {
  const fields = blocks.block_types![0].children;
  const first = defaultValues(fields);
  const second = defaultValues(fields);
  expect(first).toEqual({
    title: '',
    options: { wide: false, order: 0 },
    buttons: [{ label: 'Read', url: '/blog' }],
  });
  expect(first.buttons).not.toBe(second.buttons);
  const values = {
    blocks: [
      { ...first, type: 'hero', title: 'Ready' },
      { ...second, type: 'hero', buttons: [{ label: '' }] },
    ],
  };
  const errors = requiredErrors([blocks], values, (_, vars) => String(vars?.fields));
  expect(errors).toEqual({ 'blocks.1.title': 'Title', 'blocks.1.buttons.0.label': 'Label' });
  expect(clearFieldErrors(errors, 'blocks.1.title')).toEqual({
    'blocks.1.buttons.0.label': 'Label',
  });
  expect(clearFieldErrors(errors, 'blocks')).toEqual({});
});

test('translation actions edit text leaves without changing block types, links or media', () => {
  const hero = {
    type: 'hero',
    title: 'Welcome',
    external: 'https://example.org/page',
    cover: '/uploads/photo.jpg',
    buttons: [{ label: 'Read', url: 'blog', href: 'details' }],
    options: { wide: false, order: 0 },
    extra: 'Unknown key',
  };
  const source = { blocks: [hero] };
  expect(originalText([blocks], source)).toContainEqual({
    path: 'blocks.0.buttons.0.label',
    label: 'Page blocks / 1. Hero / Buttons / 1 / Label',
    text: 'Read',
  });
  expect(translationText([blocks], source)).toEqual({
    'blocks.0.title': 'Welcome',
    'blocks.0.buttons.0.label': 'Read',
  });
  const translated = applyTranslation([blocks], source, {
    'blocks.0.title': 'Добро пожаловать',
    'blocks.0.buttons.0.label': 'Читать',
    'blocks.0.buttons.0.url': 'other',
    'blocks.0.buttons.0.href': 'other',
    'blocks.0.type': 'other',
    'blocks.0.cover': 'other',
    'blocks.0.external': 'other',
    'blocks.0.options.order': 'other',
    'blocks.0.extra': 'other',
  });
  expect(translated).toEqual({
    blocks: [
      { ...hero, title: 'Добро пожаловать', buttons: [{ ...hero.buttons[0], label: 'Читать' }] },
    ],
  });
  expect(hero.title).toBe('Welcome');
  expect(hero.buttons[0].label).toBe('Read');
});

test('scalar arrays inside blocks translate text only and validate individual indices', () => {
  const fields: FieldDefinition[] = [
    { name: 'labels', type: 'array', label: 'Labels', item: { type: 'text' } },
    { name: 'ids', type: 'array', label: 'IDs', item: { type: 'relation', relation_type: 'page' } },
    { name: 'enabled', type: 'array', label: 'Flags', item: { type: 'boolean' } },
    { name: 'numbers', type: 'array', label: 'Hours', item: { type: 'number' } },
  ];
  const schema: FieldDefinition = {
    ...blocks,
    block_types: [{ name: 'items', label: 'Items', children: fields }],
  };
  const source = {
    blocks: [
      {
        type: 'items',
        labels: ['Hello', '/blog'],
        ids: ['entry'],
        enabled: [false],
        numbers: [0, undefined],
      },
    ],
  };
  expect(requiredErrors([schema], source, (_, vars) => String(vars?.fields))).toEqual({
    'blocks.0.numbers.1': 'Hours',
  });
  expect(translationText([schema], source)).toEqual({ 'blocks.0.labels.0': 'Hello' });
  expect(
    applyTranslation([schema], source, {
      'blocks.0.labels.0': 'Привет',
      'blocks.0.labels.1': 'changed',
      'blocks.0.ids.0': 'changed',
    })
  ).toEqual({
    blocks: [{ ...source.blocks[0], labels: ['Привет', '/blog'] }],
  });
  expect(source.blocks[0].labels[0]).toBe('Hello');
});
