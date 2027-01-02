import path from 'node:path';

import { expect, test } from '@playwright/test';

import { blocksAt, transfer } from '../../core/admin/components/visual/tree';
import type { FieldDefinition } from '../../core/admin/lib/contentTypes';
import preset from '../../examples/page-builder/content-types.json';
import { isBlockDesign, layoutProps, cellProps } from '../../packages/visual/design';
import { readStyles } from '../../packages/visual/global';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';
import { watchPrefetch } from './next-prefetch';
import { expectPreviewHeadingSize } from './visual-style';

const field = preset.page.fields.find((f) => f.name === 'blocks') as FieldDefinition;

test('moving between containers keeps paths, siblings and schema limits', () => {
  const leaf = { type: 'text', title: 'Intro' };
  const box = { type: 'container', blocks: [leaf] };
  const tree = [leaf, box, { type: 'container', blocks: [box] }, { type: 'hero' }];
  const moved = transfer(tree, field, [0], [2, 0], 0)!;
  expect(moved.scope).toEqual([1, 0]);
  expect(blocksAt(moved.blocks, [1, 0])).toEqual([leaf, leaf]);
  expect(blocksAt(tree, [2, 0])).toEqual([leaf]);
  expect(transfer(tree, field, [2], [2, 0], 1)).toBeUndefined();
  expect(transfer(tree, field, [2], [1], 0)).toBeUndefined();
  expect(transfer(tree, field, [3], [1], 1)).toBeUndefined();
  expect(transfer(tree, field, [0], [1], 0, ['hero'])).toBeUndefined();
  expect(
    transfer([leaf, { ...box, blocks: Array(12).fill(leaf) }], field, [0], [1], 0)
  ).toBeUndefined();
  const lifted = transfer(tree, field, [2, 0], [], 1)!;
  expect(lifted.blocks[1]).toEqual(box);
  expect(blocksAt(lifted.blocks, [3])).toEqual([]);
});

test('track geometry and project properties only emit validated CSS values', () => {
  const value = {
    tracks: [2, 1],
    span: 2,
    tablet: { vertical: 'end' },
    mobile: { tracks: [1], span: 1 },
  };
  expect(isBlockDesign(value)).toBeTruthy();
  expect(layoutProps(value).style['--layout-tablet-tracks']).toBe('minmax(0,2fr) minmax(0,1fr)');
  expect(layoutProps(value).style['--layout-mobile-count']).toBe('1');
  expect(cellProps(value).style['--cell-mobile-span']).toBe('1');
  for (const tracks of [[], [0], [true], [1, 2, 3, 4, 5], ['auto'], [13], [1.1], ['url(x)']]) {
    expect(isBlockDesign({ tablet: { tracks } })).toBeFalsy();
    expect(layoutProps({ tracks }).style['--layout-desktop-count']).toBe('1');
  }
  expect(
    readStyles({
      color: '#223344',
      background: 'red',
      accent: 'url(x)',
      font: 'initial',
      size: 97,
      radius: -1,
      gap: 0,
      maxWidth: 1800,
    })
  ).toEqual({ color: '#223344', gap: 0 });
});

test('edit nested grids, move sections, preview site defaults and publish', async ({
  page,
  request,
}) => {
  test.setTimeout(150000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const config = API_URL + '/api/settings/theme';
  const original = (await (await request.get(schema, { headers })).json()).fields.filter(
    (f: { source?: string }) => !f.source
  );
  const previous = (await (await request.get(config, { headers })).json()).globalStyles;
  const slug = 'grid-' + Date.now();
  const tool = (id: string) => page.getByTestId('visual-' + id);
  const row = (id: string) => page.locator('[data-visual-index="' + id + '"]');
  const project = (key: string) => page.getByTestId('project-' + key);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const beforeLeaving = watchPrefetch(page, errors);
  await page.setViewportSize({ width: 1480, height: 980 });
  await login(page);
  try {
    expect(
      (await request.put(schema, { headers, data: { fields: preset.page.fields } })).ok()
    ).toBeTruthy();
    await beforeLeaving();
    await page.goto(ADMIN_URL + '/content/new?type=page');
    await page.locator('#field-title').fill(slug);
    await page.getByTestId('open-visual-editor').first().click();
    await tool('template-page-0').click();
    await tool('tab-design').click();
    await tool('artwork').selectOption('product');
    await tool('select').selectOption('1');
    await tool('wrap').click();
    await tool('tracks').selectOption('2');
    await tool('track-0').press('ArrowRight');
    await tool('vertical').selectOption('center');
    await tool('gap').fill('19');
    await tool('mobile').click();
    await tool('tracks').selectOption('1');
    await tool('desktop').click();
    const layout = row('1').locator('[data-visual-layout]').first();
    await expect(layout).toHaveCSS('align-items', 'center');
    await expect(layout).toHaveCSS('gap', '19px');
    await tool('select').selectOption('2');
    await tool('into-1').click();
    await expect(row('1.1')).toBeVisible();
    await tool('lift').click();
    await expect(row('2')).toBeVisible();
    await page.locator('[data-visual-drag="2"]').dragTo(row('1.0'));
    await expect(row('1.1')).toBeVisible();
    await tool('undo').click();
    await expect(row('2')).toBeVisible();
    await tool('redo').click();
    await expect(row('1.1')).toBeVisible();
    await tool('select').selectOption('1');
    await tool('wrap').click();
    await expect(row('1.1.0')).toBeVisible();
    await tool('enter').click();
    await expect(tool('wrap')).toHaveCount(0);
    const title = row('1.1.0').locator('[data-visual-field="title"]').first();
    await title.fill('Deep title');
    await tool('tab-design').click();
    await tool('span').selectOption('2');
    await tool('headingSize').fill('29');
    await tool('tab-project').click();
    await project('background').fill('#f8eedb');
    await project('accent').fill('#934422');
    await project('headingSize').fill('46');
    await project('maxWidth').fill('1152');
    await project('headingFont').selectOption('serif');
    await expectPreviewHeadingSize(row('0').locator('h1'), 'project', 46);
    await expectPreviewHeadingSize(row('1.1.0').locator('h2').first(), 'desktop', 29);
    expect((await (await request.get(config)).json()).globalStyles).toEqual(previous);
    await project('save').click();
    await expect(tool('sidebar').getByRole('status')).toContainText('Site style saved');
    const savedStyles = (await (await request.get(config)).json()).globalStyles;
    // A second administrator changes the palette after this editor was opened.
    const elsewhere = { ...savedStyles, gap: 22 };
    expect(
      (await request.put(config, { headers, data: { globalStyles: elsewhere } })).ok()
    ).toBeTruthy();
    await project('gap').fill('33');
    await project('save').click();
    await expect(tool('sidebar').getByRole('status')).toContainText('Settings changed');
    expect((await (await request.get(config)).json()).globalStyles).toEqual(elsewhere);
    page.once('dialog', (dialog) => dialog.dismiss());
    await tool('apply').click();
    await expect(project('gap')).toHaveValue('33');
    await project('revert').click();
    await tool('tab-design').click();
    await tool('parent').click();
    await tool('parent').click();
    if (process.env.VISUAL_SCREENSHOTS)
      await page.screenshot({ path: path.join(process.env.VISUAL_SCREENSHOTS, 'grid-editor.png') });
    await tool('apply').click();
    await page.locator('#status').selectOption('published');
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page).toHaveURL(/\/content\?type=page$/);
    await beforeLeaving();
    await page.goto(SITE_URL + '/' + slug);
    await expect(page.locator('body')).toHaveCSS('background-color', 'rgb(248, 238, 219)');
    await expect(page.locator('h1').first()).toHaveCSS('font-size', '46px');
    await expect(page.getByRole('heading', { name: 'Deep title' })).toHaveCSS('font-size', '29px');
    await expect(page.locator('[data-artwork="product"] svg')).toBeVisible();
    const grids = page.locator('[data-visual-layout]');
    await expect(grids).toHaveCount(2);
    const widths = () =>
      grids
        .first()
        .evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(' ').map(parseFloat));
    const desktop = await widths();
    expect(desktop).toHaveLength(2);
    expect(desktop[0] / desktop[1]).toBeCloseTo(2, 1);
    const nestedCards = page.locator('[data-block="features"] [data-visual-grid]');
    expect(
      await nestedCards.evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(' ').length)
    ).toBe(1);
    await expect(grids.first()).toHaveCSS('gap', '19px');
    await page.setViewportSize({ width: 375, height: 800 });
    expect(await widths()).toHaveLength(1);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      375
    );
    expect(errors).toEqual([]);
  } finally {
    expect(
      (await request.put(config, { headers, data: { globalStyles: previous } })).ok()
    ).toBeTruthy();
    const removed = await request.delete(API_URL + '/api/content/page/' + slug, { headers });
    expect([204, 404]).toContain(removed.status());
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});
