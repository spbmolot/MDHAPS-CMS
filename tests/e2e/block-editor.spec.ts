import { expect, test } from '@playwright/test';
import type { FieldDefinition } from '../../core/admin/lib/contentTypes';
import {
  blockLinks,
  changeLink,
  copyListItem,
  linkedDraft,
  newBlockId,
  sameSourceField,
} from '../../core/admin/lib/blockIdentity';
import { compatible } from '../../core/admin/components/visual/LibraryTemplates';
import { blockLabels } from '../../core/admin/components/translation-center/BlockLabels';
import { applyTranslation, translationText } from '../../core/admin/lib/fieldValues';
import { translatedBlocks } from '../../packages/visual/block-matching';
import preset from '../../examples/page-builder/content-types.json';
import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

const field = preset.page.fields.find((f) => f.name === 'blocks') as FieldDefinition;
const fields = [field];
const id = (n: number) => n.toString(16).padStart(32, '0');
const quote = (text: string) => ({ type: 'quote', title: text, text });
const source = {
  blocks: [
    { ...quote('A'), _block_id: id(1), _design: { color: '#aa0000' } },
    { ...quote('B'), _block_id: id(2), _design: { color: '#0011aa' } },
  ],
};

test('identity: cloning a library section renews nested IDs, never plain array values', () => {
  const section = { type: 'container', _block_id: id(4), blocks: source.blocks };
  const copied = copyListItem(field, section);
  const ids = [copied._block_id, ...copied.blocks.map((b) => b._block_id)];
  expect(new Set(ids).size).toBe(3);
  for (const token of ids) {
    expect(token).toMatch(/^[0-9a-f]{32}$/);
    expect([id(1), id(2), id(4)]).not.toContain(token);
  }
  expect(compatible(field, [copied])).toBe(true);
  expect(compatible(field, [{ ...copied, _block_id: 'bad' }])).toBe(false);
  expect(source.blocks[0]._block_id).toBe(id(1));
  const array: FieldDefinition = {
    type: 'array',
    name: 'rows',
    label: 'Rows',
    item: { children: fields },
  };
  const entry = copyListItem(array, { type: 'ordinary', blocks: [section] });
  expect(entry).not.toHaveProperty('_block_id');
  expect(entry.blocks[0].blocks[0]._block_id).not.toBe(id(1));
});

test('identity: editor links only unique legacy matches and keeps explicit local blocks', () => {
  const draft = { blocks: [quote('Вторая'), quote('Первая')] };
  expect(blockLinks(fields, source, draft).links.size).toBe(0);
  expect(linkedDraft(fields, source, draft)).toEqual(draft);
  const first = changeLink(fields, draft, 'blocks.0', id(2));
  const local = changeLink(fields, first, 'blocks.1', newBlockId());
  const result = blockLinks(fields, source, local);
  expect(result.links.get('blocks.0')?.path).toBe('blocks.1');
  expect(result.links.has('blocks.1')).toBe(false);
  expect(result.reserved.has(id(2))).toBe(true);
  expect(draft.blocks[0]).not.toHaveProperty('_block_id');
  const unmatched = linkedDraft(fields, { blocks: [quote('A')] }, { blocks: [quote('B')] });
  expect(unmatched).toEqual({ blocks: [quote('B')] });
  const linked = linkedDraft(fields, source, { blocks: [quote('B'), quote('A')] });
  expect(linked.blocks).toMatchObject([{ _block_id: id(2) }, { _block_id: id(1) }]);
  const edited = applyTranslation(fields, linked, {
    'blocks.0.title': 'Другой',
    'blocks.0._block_id': 'invalid',
  });
  expect(translationText(fields, edited)).not.toHaveProperty('blocks.0._block_id');
  expect(edited.blocks).toMatchObject([{ _block_id: id(2) }, { _block_id: id(1) }]);
  expect(Object.keys(blockLabels).sort()).toEqual([
    'ar',
    'de',
    'en',
    'es',
    'fr',
    'hi',
    'ja',
    'pt',
    'ru',
    'zh',
  ]);
});

test('identity: moving a section between containers does not reopen translation review', () => {
  const [a, b] = source.blocks;
  const left = { type: 'container', _block_id: id(3), blocks: [a] };
  const right = { type: 'container', _block_id: id(4), blocks: [b] };
  const before = [left, right];
  const after = [
    { ...right, blocks: [b, a] },
    { ...left, blocks: [] },
  ];
  expect(sameSourceField('blocks', before, after)).toBe(true);
  expect(sameSourceField('blocks', [quote('A'), quote('B')], [b, a])).toBe(true);
  expect(sameSourceField('blocks', [a, b], [{ ...b, text: 'changed' }, a])).toBe(false);
  expect(sameSourceField('blocks', [a, b], [{ ...b, _block_id: id(3) }, a])).toBe(false);
  expect(sameSourceField('items', [quote('A'), quote('B')], [quote('B'), quote('A')])).toBe(false);
  const linked = blockLinks(fields, { blocks: before }, { blocks: after });
  expect(linked.links.get('blocks.0.blocks.1')?.path).toBe('blocks.0.blocks.0');
  const styled = translatedBlocks(before, after, true);
  expect(styled[0]).toMatchObject({ blocks: [b, a] });
});

test('match an ambiguous translation, preview, duplicate, undo and preserve links on save', async ({
  page,
  request,
}) => {
  test.setTimeout(110_000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const original = (await (await request.get(schema, { headers })).json()).fields.filter(
    (f: { source?: string }) => !f.source
  );
  const locale = await request.post(API_URL + '/api/i18n/locales', {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());
  const slug = 'links-' + Date.now();
  const content = API_URL + '/api/content/page';
  const translations = API_URL + '/api/i18n/content/page/' + slug + '/translations';
  const editor = ADMIN_URL + '/content/edit?type=page&slug=' + slug + '&translation=ru';
  const form = page.getByTestId('translation-editor');
  const link = (i: number) => form.getByTestId('block-link-blocks.' + i);
  const tool = (name: string) => page.getByTestId('visual-' + name);
  const displayed = (i: number) =>
    page.locator('[data-visual-index="' + i + '"] [data-block="quote"]');
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  try {
    expect(
      (await request.put(schema, { headers, data: { fields: preset.page.fields } })).ok()
    ).toBeTruthy();
    const created = await request.post(content, {
      headers,
      data: { slug, status: 'draft', fields: { title: 'Quotes', ...source } },
    });
    expect(created.status()).toBe(201);
    const draft = await request.post(translations, {
      headers,
      data: {
        locale_code: 'ru',
        status: 'draft',
        fields: { title: 'Цитаты', blocks: [quote('Вторая'), quote('Первая')] },
      },
    });
    expect(draft.status()).toBe(201);
    await page.goto(editor);
    await expect(link(0)).toBeVisible();
    await expect(link(1)).toHaveValue('');
    await link(0).selectOption(id(2));
    await expect(link(1).locator('option[value="' + id(2) + '"]')).toHaveJSProperty(
      'disabled',
      true
    );
    await expect(link(1)).toHaveValue(id(1));
    await form.getByTestId('open-visual-editor').click();
    await expect(displayed(0)).toHaveCSS('color', 'rgb(0, 17, 170)');
    await tool('down').click();
    await expect(displayed(0)).toHaveCSS('color', 'rgb(170, 0, 0)');
    await tool('undo').click();
    await expect(displayed(0)).toHaveCSS('color', 'rgb(0, 17, 170)');
    await tool('duplicate').click();
    await tool('apply').click();
    await expect(link(1)).toHaveValue('local');
    await expect(link(2)).toHaveValue(id(1));
    await link(2).selectOption('local');
    const save = page.waitForResponse(
      (r) => r.url() === translations + '/ru' && r.request().method() === 'PUT'
    );
    await form.getByRole('button', { name: 'Save translation' }).click();
    const saved = await save;
    expect(saved.ok()).toBeTruthy();
    const blocks = saved.request().postDataJSON().fields.blocks;
    expect(blocks[0]._block_id).toBe(id(2));
    expect(blocks[0]).not.toHaveProperty('_design');
    expect(new Set(blocks.map((b: { _block_id: string }) => b._block_id)).size).toBe(3);
    expect(blocks[2]._block_id).not.toBe(id(1));
    await page.goto(editor);
    await form.getByTestId('block-links').getByRole('button').click();
    await expect(link(0)).toHaveValue(id(2));
    await expect(link(2)).toHaveValue('local');
  } finally {
    const removed = await request.delete(content + '/' + slug, { headers });
    expect([204, 404]).toContain(removed.status());
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});
