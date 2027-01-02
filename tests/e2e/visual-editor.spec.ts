import path from 'node:path';

import { expect, test } from '@playwright/test';

import {
  initial,
  jump,
  moveBlock,
  readPage,
  record,
} from '../../core/admin/components/visual/history';
import preset from '../../examples/page-builder/content-types.json';
import {
  designLayer,
  isBlockDesign,
  replaceLayer,
  resolveDesign,
  designProps,
  designStyle,
} from '../../packages/visual/design';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';
import { watchPrefetch } from './next-prefetch';
import { expectPreviewHeadingSize } from './visual-style';

test('responsive settings inherit by property, preserve explicit resets and reject untrusted styles', () => {
  const base = { padY: 15, color: '#ffffaa', backgroundImage: '/uploads/hero.jpg' };
  const tablet = replaceLayer(base, 'tablet', { padY: 0, hidden: true, columns: 2 });
  const design = replaceLayer(tablet, 'mobile', { hidden: false, backgroundImage: null });
  expect(resolveDesign(design, 'desktop')).toEqual(base);
  expect(designLayer(design, 'tablet')).toEqual({ padY: 0, hidden: true, columns: 2 });
  expect(resolveDesign(design, 'mobile')).toEqual({
    padY: 0,
    hidden: false,
    columns: 2,
    color: base.color,
    backgroundImage: null,
  });
  expect(designProps(design)['data-visual-hide']).toBe('tablet');
  expect(designStyle(design)).toMatchObject({
    paddingBlock: '15px',
    backgroundImage: 'url("/uploads/hero.jpg")',
  });
  expect(designStyle(design, '', 'mobile')).toMatchObject({
    paddingBlock: '0px',
    backgroundImage: 'none',
  });
  expect(designProps(design).style?.['--v-mobile-backgroundImage']).toBe('none');
  expect(replaceLayer(replaceLayer(design, 'mobile', {}), 'tablet', {})).toEqual(base);
  expect(replaceLayer(design, 'desktop', {})).toEqual({
    tablet: tablet.tablet,
    mobile: design.mobile,
  });
  expect(
    isBlockDesign({ mobile: { gap: 96, radius: 80, columns: 4, hidden: false } })
  ).toBeTruthy();
  for (const bad of [
    { columns: 0 },
    { columns: 5 },
    { columns: 1.25 },
    { hidden: 'true' },
    { gap: 97 },
    { radius: -1 },
    { font: 'constructor' },
    { tablet: {} },
    { mobile: null },
    { backgroundImage: 'url(https://invalid.test/)' },
    { color: '#fff;display:none' },
    { display: 'block' },
    [],
    null,
  ]) {
    expect(isBlockDesign({ tablet: bad })).toBeFalsy();
    expect(designProps({ mobile: bad })).toEqual({});
  }
});

test('visual history coalesces typing and preserves the opening snapshot on a new branch', () => {
  const page = readPage({ blocks: [{ type: 'hero', _design: { size: 21 } }, { type: 'text' }] });
  const tick = (title: string, time: number) => ({
    page: { ...page, title },
    active: 0,
    label: 'Title',
    group: 'page.title',
    time,
  });
  let state = record(initial(page, 'Start'), tick('A', 200));
  state = record(state, tick('AB', 500));
  expect(state.cursor).toBe(1);
  state = record(state, tick('ABC', 2000));
  expect(state.cursor).toBe(2);
  state = record(jump(state, 1), tick('Other', 2200));
  expect(state.items.map((row) => row.page.title)).toEqual(['', 'AB', 'Other']);
  expect(jump(state, 3)).toBe(state);
  for (let i = 0; i < 100; i++) state = record(state, tick('Step ' + i, 4000 + i * 1000));
  expect(state.items).toHaveLength(81);
  expect(state.items[0].page).toBe(page);
  expect(moveBlock(page.blocks, 0, 1)[1]).toBe(page.blocks[0]);
  expect(moveBlock(page.blocks, 0, 2)).toBe(page.blocks);
  expect(page.blocks[0]).toMatchObject({ _design: { size: 21 } });
});

test('compose a page visually, undo, apply to the form and publish the styled blocks', async ({
  page,
  request,
}) => {
  test.setTimeout(150_000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const before = await request.get(schema, { headers });
  expect(before.ok()).toBeTruthy();
  const original = (await before.json()).fields.filter((f: { source?: string }) => !f.source);
  const slug = 'canvas-' + Date.now();
  const endpoint = API_URL + '/api/content/page/' + slug;
  const tool = (id: string) => page.getByTestId('visual-' + id);
  const block = (index: number) => page.locator('[data-visual-index="' + index + '"]');
  const field = (index: number, name: string) =>
    block(index).locator('[data-visual-field="' + name + '"]');
  const open = () => page.getByTestId('open-visual-editor').first().click();
  const form = (path: string) => page.locator('[id="field-blocks.' + path + '"]');
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const beforeLeaving = watchPrefetch(page, errors);
  await page.setViewportSize({ width: 1440, height: 950 });
  await login(page);
  try {
    await beforeLeaving();
    await page.goto(ADMIN_URL + '/settings/content-types/page');
    await page.getByTestId('apply-page-blocks').click();
    await page.getByRole('button', { name: 'Review changes' }).click();
    await page.getByRole('button', { name: 'Save Changes' }).click();
    await expect(page).toHaveURL(/\/settings\/content-types$/);
    await beforeLeaving();
    await page.goto(ADMIN_URL + '/content/new?type=page');
    await page.locator('#field-title').fill(slug);
    await open();
    await tool('template-page-0').click();
    await expect(block(2)).toBeVisible();
    await field(0, 'title').fill('Our house');
    await field(1, 'items.0.title').fill('Kitchen');
    await expect(page.locator('[id="field-visual.1.items.0.title"]')).toHaveValue('Kitchen');
    await tool('tab-design').click();
    await tool('headingSize').pressSequentially('48');
    await expectPreviewHeadingSize(block(1).locator('h2'), 'desktop', 48);
    await tool('padX').fill('25');
    await tool('background').fill('#ffccbb');
    await tool('color').fill('#081828');
    await tool('undo').click();
    await expect(tool('color')).not.toHaveValue('#081828');
    await page.keyboard.press('Control+Shift+z');
    await expect(tool('color')).toHaveValue('#081828');
    await tool('font').selectOption('serif');
    await tool('columns-3').click();
    await tool('gap').fill('28');
    await tool('radius').fill('20');
    await tool('tablet').click();
    await tool('columns-2').click();
    await tool('gap').fill('18');
    await tool('headingSize').fill('36');
    const grid = block(1).locator('[data-visual-grid]');
    await expect(grid).toHaveCSS('gap', '18px');
    await expectPreviewHeadingSize(block(1).locator('h2'), 'tablet', 36);
    await tool('hidden').check();
    await expect(block(1).locator('[data-visual-hidden]')).toBeVisible();
    await tool('preview').click();
    await expect(block(1)).toHaveCount(0);
    await tool('preview').click();
    await tool('mobile').click();
    await expect(tool('hidden')).toBeChecked();
    await tool('hidden').uncheck();
    await expect(grid).toBeVisible();
    await expect(grid).toHaveCSS('gap', '18px');
    await tool('headingSize').fill('24');
    await tool('columns-1').click();
    await tool('padX').fill('0');
    await tool('color').fill('#233445');
    await expectPreviewHeadingSize(block(1).locator('h2'), 'mobile', 24);
    await expect(block(1).locator('h3').first()).toHaveCSS('color', 'rgb(35, 52, 69)');
    await tool('clear-headingSize').click();
    await expectPreviewHeadingSize(block(1).locator('h2'), 'tablet', 36);
    await tool('headingSize').fill('24');
    await tool('width').fill('640');
    await expect(tool('tablet')).toHaveAttribute('aria-pressed', 'true');
    await expect(block(1).locator('[data-visual-hidden]')).toBeVisible();
    await tool('width').fill('639');
    await expect(tool('mobile')).toHaveAttribute('aria-pressed', 'true');
    await expectPreviewHeadingSize(block(1).locator('h2'), 'mobile', 24);
    await tool('reset-device').click();
    await expect(tool('hidden')).toBeChecked();
    await tool('undo').click();
    await expectPreviewHeadingSize(block(1).locator('h2'), 'mobile', 24);
    await tool('desktop').click();
    await expect(grid).toHaveCSS('gap', '28px');
    await expectPreviewHeadingSize(block(1).locator('h2'), 'desktop', 48);
    await tool('copy-style').click();
    await tool('select').selectOption('0');
    await tool('paste-style').click();
    await expectPreviewHeadingSize(block(0).locator('h1'), 'desktop', 48);
    await tool('undo').click();
    await tool('select').selectOption('1');
    await tool('tab-library').click();
    await tool('template-name').fill('Private layout');
    await tool('template-save').click();
    await tool('template-local-0').click();
    await expect(block(5)).toBeVisible();
    await tool('undo').click();
    await expect(block(3)).toHaveCount(0);
    const width = () => tool('page').evaluate((el) => el.clientWidth);
    await tool('tablet').click();
    await expect.poll(width).toBe(768);
    await tool('mobile').click();
    await expect.poll(width).toBe(390);
    await tool('preview').click();
    await expect(tool('sidebar')).toBeHidden();
    await expect(page.locator('[data-visual-canvas] [contenteditable]')).toHaveCount(0);
    await tool('preview').click();
    await tool('desktop').click();
    await expect.poll(width).toBe(1280);
    await page.locator('[data-visual-scroll]').evaluate((el) => {
      el.scrollTop = 0;
    });
    await page.locator('[data-visual-drag="0"]').dragTo(block(1));
    await expect(field(1, 'title')).toHaveText('Our house');
    await expect(field(0, 'items.0.title')).toHaveText('Kitchen');
    await tool('tab-history').click();
    await tool('history-0').click();
    await expect(block(0)).toHaveCount(0);
    await expect(tool('undo')).toBeDisabled();
    await tool('sidebar').locator('ol button').first().click();
    await expect(field(0, 'items.0.title')).toHaveText('Kitchen');
    await tool('tab-library').click();
    await tool('template-page-2').click();
    const faq = page.locator('[data-visual-canvas] [data-block="faq"]');
    await expect(faq.locator('[data-visual-field="items.0.text"]')).toBeVisible();
    await faq.locator('[data-visual-field="items.0.text"]').fill('From our studio');
    await tool('preview').click();
    await faq.locator('summary').first().click();
    await expect(faq.locator('details p').first()).toHaveText('From our studio');
    await tool('preview').click();
    await tool('undo').click();
    await tool('undo').click();
    await expect(faq).toHaveCount(0);
    await tool('apply').click();
    await expect(form('1.title')).toHaveValue('Our house');
    await expect(form('0.items.0.title')).toHaveValue('Kitchen');
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page).toHaveURL(/\/content\?type=page$/);
    expect((await request.get(endpoint)).status()).toBe(404);

    await beforeLeaving();
    await page.goto(ADMIN_URL + '/content/edit?type=page&slug=' + slug);
    await open();
    await expect(field(0, 'items.0.title')).toHaveText('Kitchen');
    await field(1, 'title').fill('Not applied');
    page.once('dialog', (dialog) => dialog.accept());
    await tool('close').click();
    await expect(form('1.title')).toHaveValue('Our house');
    await page.locator('#status').selectOption('published');
    await page.getByRole('button', { name: 'Save Changes' }).click();
    await expect(page).toHaveURL(/\/content\?type=page$/);
    await page.getByTestId('visual-link-' + slug).click();
    await expect(field(0, 'items.0.title')).toHaveText('Kitchen');
    await field(0, 'items.0.title').fill('Draft only');
    await tool('apply').click();
    await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toContainText('#1');
    await beforeLeaving();
    await page.reload();
    await expect(field(0, 'items.0.title')).toHaveText('Draft only');
    await tool('close').click();
    const saved = await request.get(endpoint);
    expect((await saved.json()).fields.blocks[0]._design).toMatchObject({
      padX: 25,
      color: '#081828',
      background: '#ffccbb',
      headingSize: 48,
      font: 'serif',
      columns: 3,
      tablet: { gap: 18, columns: 2, hidden: true, headingSize: 36 },
      mobile: { columns: 1, hidden: false, padX: 0, headingSize: 24, color: '#233445' },
    });
    await beforeLeaving();
    await page.goto(SITE_URL + '/' + slug);
    const published = page.locator('[data-block="features"]');
    await expect(published).toHaveCSS('padding-left', '25px');
    await expect(published).toHaveCSS('background-color', 'rgb(255, 204, 187)');
    await expect(published.locator('h2')).toHaveCSS('font-size', '48px');
    await expect(published.locator('h3').first()).toHaveText('Kitchen');
    await expect(published.locator('h3').first()).toHaveCSS('color', 'rgb(8, 24, 40)');
    await expect(published).toHaveCSS('border-radius', '20px');
    await expect(published.locator('[data-visual-grid]')).toHaveCSS('gap', '28px');
    for (const width of [1024, 1023, 768, 640, 639, 390]) {
      await page.setViewportSize({ width, height: 844 });
      if (width >= 640 && width < 1024) await expect(published).toBeHidden();
      else await expect(published).toBeVisible();
    }
    await expect(published).toHaveCSS('padding-left', '0px');
    await expect(published.locator('h2')).toHaveCSS('font-size', '24px');
    await expect(published.locator('h3').first()).toHaveCSS('color', 'rgb(35, 52, 69)');
    await expect(published.locator('[data-visual-grid]')).toHaveCSS('gap', '18px');
    expect(
      await published
        .locator('[data-visual-grid]')
        .evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(' ').length)
    ).toBe(1);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      390
    );
    expect(errors).toEqual([]);
  } finally {
    const removed = await request.delete(endpoint, { headers });
    expect([204, 404]).toContain(removed.status());
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});

test('extend an existing page schema and keep a usable page title when the cover is hidden', async ({
  page,
  request,
}) => {
  test.setTimeout(110_000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const before = await request.get(schema, { headers });
  expect(before.ok()).toBeTruthy();
  const original = (await before.json()).fields.filter((f: { source?: string }) => !f.source);
  const old = preset.page.fields.find((f) => f.name === 'blocks')!;
  const custom = {
    ...old,
    label: 'Client layout',
    maxItems: 20,
    block_types: old
      .block_types!.filter((b) => ['hero', 'features', 'text', 'gallery', 'cta'].includes(b.name))
      .map((b) => (b.name === 'features' ? { ...b, label: 'Client cards' } : b)),
  };
  const fields = [
    ...original
      .filter((f: { name: string }) => f.name !== 'blocks')
      .map((f: { name: string }) => (f.name === 'body' ? { ...f, required: false } : f)),
    custom,
  ];
  const slug = 'cover-' + Date.now();
  const endpoint = API_URL + '/api/content/page/' + slug;
  const tool = (id: string) => page.getByTestId('visual-' + id);
  const capture = async (name: string) => {
    if (process.env.VISUAL_SCREENSHOTS)
      await page.screenshot({
        path: path.join(process.env.VISUAL_SCREENSHOTS, name + '.png'),
        animations: 'disabled',
      });
  };
  await page.setViewportSize({ width: 1440, height: 970 });
  try {
    expect((await request.put(schema, { headers, data: { fields } })).ok()).toBeTruthy();
    await login(page);
    await page.goto(ADMIN_URL + '/settings/content-types/page');
    await page.getByTestId('apply-page-blocks').click();
    await expect(page.getByTestId('apply-page-blocks')).toHaveCount(0);
    await page.getByRole('button', { name: 'Review changes' }).click();
    await page.getByRole('button', { name: 'Save Changes' }).click();
    await expect(page).toHaveURL(/\/settings\/content-types$/);
    const next = (await (await request.get(schema, { headers })).json()).fields.find(
      (f: { name: string }) => f.name === 'blocks'
    );
    expect(next).toMatchObject({ label: 'Client layout', maxItems: 20 });
    expect(next.block_types).toHaveLength(11);
    expect(next.block_types.slice(0, 5)).toMatchObject(
      custom.block_types.map(({ name, label }) => ({ name, label }))
    );
    await page.goto(ADMIN_URL + '/content/new?type=page');
    await page.locator('#field-title').fill('Design services');
    await page.getByTestId('open-visual-editor').first().click();
    await tool('template-filter-pages').click();
    await tool('template-page-2').click();
    await tool('tab-library').click();
    await tool('template-filter-sections').click();
    await tool('template-search').fill('pricing');
    await expect(
      tool('templates').locator('[data-testid^="visual-template-section-"]').first()
    ).toBeVisible();
    await tool('template-search').fill('');
    await capture('library');
    await tool('tab-design').click();
    await tool('mobile').click();
    await tool('hidden').check();
    const canvas = page.locator('[data-visual-canvas]');
    await tool('preview').click();
    await expect(canvas.locator('h1:visible')).toHaveText('Design services');
    await tool('preview').click();
    await tool('select').selectOption('2');
    await expect(tool('columns-1')).toHaveAttribute('aria-pressed', 'true');
    await capture('mobile');
    await tool('desktop').click();
    await expect(tool('columns-3')).toHaveAttribute('aria-pressed', 'true');
    await capture('desktop');
    await tool('apply').click();
    await page.locator('#slug').fill(slug);
    await page.locator('#status').selectOption('published');
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page).toHaveURL(/\/content\?type=page$/);
    await page.goto(SITE_URL + '/' + slug);
    await expect(page.locator('article h1:visible')).toHaveCount(1);
    await expect(page.locator('[data-block="hero"]')).toBeVisible();
    await page.setViewportSize({ width: 375, height: 812 });
    await expect(page.locator('[data-block="hero"]')).toBeHidden();
    await expect(page.locator('article h1:visible')).toHaveText('Design services');
    await expect(page.locator('[data-block="pricing"]')).toBeVisible();
    await page.locator('[data-block="faq"] summary').first().click();
    await expect(page.locator('[data-block="faq"] details p').first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      375
    );
  } finally {
    expect([204, 404]).toContain((await request.delete(endpoint, { headers })).status());
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});
