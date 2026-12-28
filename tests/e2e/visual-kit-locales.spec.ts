import path from 'node:path';

import { expect } from '@playwright/test';

import { siteKit } from '../../core/admin/components/visual/LibraryKits';
import preset from '../../examples/page-builder/content-types.json';
import { test } from './appearance';
import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('a localized kit keeps the page language, nested controls and preview palette on narrow screens', async ({
  page,
  request,
  preferences,
}) => {
  test.setTimeout(120000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const original = (await (await request.get(schema, { headers })).json()).fields.filter(
    (f: { source?: string }) => !f.source
  );
  const config = API_URL + '/api/settings/theme';
  const previous = (await (await request.get(config)).json()).globalStyles;
  const tool = (id: string) => page.getByTestId('visual-' + id);
  const canvas = page.locator('[data-visual-canvas]');
  const shot = async (name: string) => {
    if (process.env.VISUAL_SCREENSHOTS)
      await page.screenshot({
        path: path.join(process.env.VISUAL_SCREENSHOTS, name + '.png'),
        animations: 'disabled',
      });
  };
  await login(page);
  try {
    expect(
      (await request.put(schema, { headers, data: { fields: preset.page.fields } })).ok()
    ).toBeTruthy();
    for (const [locale, title, id] of [
      ['ru', 'Русский', 'sora'],
      ['ar', 'العربية', 'bruma'],
    ] as const) {
      const kit = siteKit(id, locale);
      await page.setViewportSize({ width: 1560, height: 1100 });
      await page.goto(ADMIN_URL + '/content/new?type=page');
      await page.getByRole('button', { name: /^(Language|Язык)$/ }).click();
      await page.getByRole('option', { name: title }).click();
      await expect.poll(preferences).toMatchObject({ locale });
      await page.locator('#field-title').fill(kit.pages[0].name);
      await page.getByTestId('open-visual-editor').first().click();
      await expect(canvas).toHaveAttribute('lang', locale);
      await tool('kits').locator('summary').click();
      await tool('kit-' + id).click();
      await tool('kit-page-0').click();
      await expect(canvas.locator('h1')).toHaveText(String(kit.pages[0].blocks[0].title));
      const kind = id === 'sora' ? 'pottery' : 'cabin';
      await expect(canvas.locator('[data-artwork="' + kind + '"] svg')).toBeVisible();
      await tool('tab-design').click();
      await tool('mobile').click();
      await tool('artwork').selectOption('product');
      await expect(canvas.locator('[data-artwork="product"] svg')).toBeVisible();
      await expect(canvas.locator('[data-artwork="' + kind + '"] svg')).toBeHidden();
      await tool('desktop').click();
      await expect(canvas.locator('[data-artwork="' + kind + '"] svg')).toBeVisible();
      await tool('tab-library').click();
      await tool('kits').locator('summary').click();
      await tool('kit-' + id).click();
      await tool('kit-preview').click();
      await expect(page.getByTestId('project-maxWidth')).toHaveValue(String(kit.styles.maxWidth));
      await shot(locale + '-project');
      await tool('tab-design').click();
      await tool('select').selectOption('2');
      await expect(tool('tracks')).toHaveValue('2');
      await tool('gap').scrollIntoViewIfNeeded();
      await shot(locale + '-layout');
      await tool('enter').click();
      await tool('tab-design').click();
      await expect(tool('span')).toBeVisible();
      await tool('parent').click();
      await tool('mobile').click();
      await expect(tool('tracks')).toHaveValue('1');
      await page.setViewportSize({ width: 360, height: 740 });
      for (const el of [tool('editor'), tool('sidebar'), canvas]) {
        expect(await el.evaluate((n) => n.scrollWidth - n.clientWidth)).toBeLessThanOrEqual(1);
      }
      page.once('dialog', (dialog) => dialog.accept());
      await tool('close').click();
      await expect(tool('editor')).toHaveCount(0);
      await page.locator('#field-title').fill('');
    }
    expect((await (await request.get(config)).json()).globalStyles).toEqual(previous);
  } finally {
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});
