import { expect, test } from '@playwright/test';

import {
  initial,
  jump,
  moveBlock,
  readPage,
  record,
} from '../../core/admin/components/visual/history';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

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
  await page.setViewportSize({ width: 1440, height: 950 });
  await login(page);
  try {
    await page.goto(ADMIN_URL + '/settings/content-types/page');
    await page.getByTestId('apply-page-blocks').click();
    await page.getByRole('button', { name: 'Review changes' }).click();
    await page.getByRole('button', { name: 'Save Changes' }).click();
    await expect(page).toHaveURL(/\/settings\/content-types$/);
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
    await expect(block(1).locator('h2')).toHaveCSS('font-size', '48px');
    await tool('padX').fill('25');
    await tool('background').fill('#ffccbb');
    await tool('color').fill('#081828');
    await tool('undo').click();
    await expect(tool('color')).not.toHaveValue('#081828');
    await page.keyboard.press('Control+Shift+z');
    await expect(tool('color')).toHaveValue('#081828');
    await tool('font').selectOption('serif');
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
    await tool('apply').click();
    await expect(form('1.title')).toHaveValue('Our house');
    await expect(form('0.items.0.title')).toHaveValue('Kitchen');
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page).toHaveURL(/\/content\?type=page$/);
    expect((await request.get(endpoint)).status()).toBe(404);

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
    });
    await page.goto(SITE_URL + '/' + slug);
    const published = page.locator('[data-block="features"]');
    await expect(published).toHaveCSS('padding-left', '25px');
    await expect(published).toHaveCSS('background-color', 'rgb(255, 204, 187)');
    await expect(published.locator('h2')).toHaveCSS('font-size', '48px');
    await expect(published.locator('h3').first()).toHaveText('Kitchen');
    await expect(published.locator('h3').first()).toHaveCSS('color', 'rgb(8, 24, 40)');
    await page.setViewportSize({ width: 390, height: 844 });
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
