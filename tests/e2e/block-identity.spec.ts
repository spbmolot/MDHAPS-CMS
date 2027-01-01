import { expect, test } from '@playwright/test';
import { translatedBlocks, matchBlocks } from '../../packages/visual/block-matching';
import preset from '../../examples/page-builder/content-types.json';
import { API_URL, SITE_URL } from './env';
import { apiHeaders } from './helpers';

const quote = (text: string, digit: string, color: string) => ({
  type: 'quote',
  title: text,
  text,
  _block_id: digit.repeat(32),
  _design: { color },
});
const a = quote('A', 'a', '#ff0000');
const b = quote('B', 'b', '#0000ff');
const linked = (q: typeof a) => ({ type: q.type, text: q.text + '!', _block_id: q._block_id });

test('reorder, move between containers and copy do not transfer styles to a neighbour', () => {
  for (const studio of [false, true]) {
    const local = quote('Local', 'c', '#cc9900');
    const source = [a, b];
    const translation = [linked(b), local, linked(a)];
    expect(translatedBlocks(source, translation, studio)).toEqual([
      { ...linked(b), _design: b._design },
      local,
      { ...linked(a), _design: a._design },
    ]);
    const container = { type: 'container', _block_id: '1'.repeat(32) };
    const moved = [{ ...container, blocks: [linked(a)] }, linked(b)];
    expect(translatedBlocks([a, { ...container, blocks: [b] }], moved, studio)).toEqual([
      { ...container, blocks: [{ ...linked(a), _design: a._design }] },
      { ...linked(b), _design: b._design },
    ]);
    expect(translatedBlocks([a], [linked(b)], studio)).toEqual([linked(b)]);
    expect(translatedBlocks([a], [{ ...linked(a), type: 'faq' }], studio)).toEqual([
      { ...linked(a), type: 'faq' },
    ]);
    expect(translatedBlocks([a, a], [linked(a)], studio)).toEqual([linked(a)]);
    expect(translatedBlocks([a], [linked(a), linked(a)], studio)).toEqual([linked(a), linked(a)]);
    expect(translation).toEqual([linked(b), local, linked(a)]);
    const styled = { ...linked(b), _design: local._design };
    expect(translatedBlocks(source, [styled], studio)).toEqual([
      { ...styled, _design: studio ? b._design : local._design },
    ]);
  }
});

test('unidentified legacy quotes require unambiguous evidence for a link', () => {
  const oldA = { type: 'quote', title: a.title, text: a.text, _design: a._design };
  const oldB = { type: 'quote', title: b.title, text: b.text, _design: b._design };
  const rows = [
    { type: 'quote', text: 'Deux' },
    { type: 'quote', text: 'Un' },
  ];
  expect(matchBlocks([oldA, oldB], rows)).toEqual([undefined, undefined]);
  expect(translatedBlocks([oldA, oldB], rows, true)).toEqual(rows);
  expect(matchBlocks([oldA, oldB], [{ text: 'B', title: 'B', type: 'quote' }, rows[1]])).toEqual([
    1, 0,
  ]);
  expect(matchBlocks([a, b], [linked(b), rows[1]])).toEqual([1, 0]);
  expect(matchBlocks([a, b], rows, new Set([a._block_id]))).toEqual([undefined, undefined]);
  expect(translatedBlocks([oldA], [rows[1]], true)).toEqual([{ ...rows[1], _design: a._design }]);
  expect(translatedBlocks([oldA], [rows[1]], false)).toEqual([rows[1]]);
});

test('Default renders reordered translated quotes, local overrides and restored layouts in HTML', async ({
  request,
  browser,
}) => {
  test.setTimeout(120000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const original = (await (await request.get(schema, { headers })).json()).fields.filter(
    (f: { source?: string }) => !f.source
  );
  const slug = 'identity-' + Date.now();
  const endpoint = API_URL + '/api/content/page';
  const locales = API_URL + '/api/i18n/locales';
  const page = await browser.newPage({ javaScriptEnabled: false });
  const added: string[] = [];
  const languages = ['ru', 'ar', 'de', 'es', 'fr', 'hi', 'ja', 'pt', 'zh'];
  const container = { type: 'container', _block_id: '1'.repeat(32) };
  try {
    expect(
      (await request.put(schema, { headers, data: { fields: preset.page.fields } })).ok()
    ).toBeTruthy();
    const created = await request.post(endpoint, {
      headers,
      data: {
        slug,
        status: 'published',
        fields: { title: 'Original', blocks: [{ ...container, blocks: [a, b] }] },
      },
    });
    expect(created.status()).toBe(201);
    for (const code of languages) {
      const locale = await request.post(locales, {
        headers,
        data: { code, name: code, native_name: code },
      });
      expect([201, 409]).toContain(locale.status());
      if (locale.status() === 201) added.push(code);
      const response = await request.post(
        API_URL + '/api/i18n/content/page/' + slug + '/translations',
        {
          headers,
          data: {
            locale_code: code,
            status: 'published',
            fields: {
              title: 'Title ' + code,
              blocks: [
                {
                  ...container,
                  blocks: [
                    { ...linked(b), text: 'B ' + code, title: 'B' },
                    { ...linked(a), text: 'A ' + code, title: 'A', _design: { color: '#009933' } },
                  ],
                },
              ],
            },
          },
        }
      );
      expect(response.status()).toBe(201);
    }
    const readColor = async (code: string, reader = page) => {
      const response = await reader.goto(SITE_URL + '/' + code + '/' + slug);
      expect(response?.status()).toBe(200);
      const quotes = reader.locator('blockquote p');
      await expect(quotes).toHaveText(['B ' + code, 'A ' + code]);
      await expect(quotes.last()).toHaveCSS('color', 'rgb(0, 153, 51)');
      return quotes.first().evaluate((node) => getComputedStyle(node).color);
    };
    for (const code of languages) expect(await readColor(code)).toBe('rgb(0, 0, 255)');
    // The revalidation queue is asynchronous. Each new visitor must receive a full 200
    // even when restoring version 1 also restores its original ETag.
    const newVisitor = async () => {
      const reader = await browser.newPage({ javaScriptEnabled: false });
      try {
        return await readColor('ru', reader);
      } finally {
        await reader.close();
      }
    };
    const changed = await request.put(endpoint + '/' + slug, {
      headers,
      data: {
        expected_version: 1,
        fields: { blocks: [{ ...container, blocks: [quote('B', 'b', '#abcdef'), a] }] },
      },
    });
    expect(changed.ok()).toBeTruthy();
    await expect.poll(newVisitor, { timeout: 15_000 }).toBe('rgb(171, 205, 239)');
    const restored = await request.post(
      endpoint + '/' + slug + '/versions/1/restore?expected_version=2',
      { headers }
    );
    expect(restored.ok()).toBeTruthy();
    const fields = (await (await request.get(endpoint + '/' + slug, { headers })).json()).fields;
    expect(fields.blocks[0].blocks).toEqual([a, b]);
    await expect.poll(newVisitor, { timeout: 15_000 }).toBe('rgb(0, 0, 255)');
  } finally {
    await page.close();
    await request.delete(endpoint + '/' + slug, { headers });
    for (const code of added) await request.delete(locales + '/' + code, { headers });
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});
