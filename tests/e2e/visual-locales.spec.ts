import path from 'node:path';
import { expect } from '@playwright/test';
import preset from '../../examples/page-builder/content-types.json';
import { test } from './appearance';
import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('new pages use the selected language and direction for the library, canvas and design panel', async ({
  page,
  request,
  preferences,
}) => {
  test.setTimeout(120_000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const before = await request.get(schema, { headers });
  expect(before.ok()).toBeTruthy();
  const original = (await before.json()).fields.filter(
    (field: { source?: string }) => !field.source
  );
  const fields = [
    ...original.filter((field: { name: string }) => field.name !== 'blocks'),
    preset.page.fields.find((field) => field.name === 'blocks'),
  ];
  const tool = (id: string) => page.getByTestId('visual-' + id);
  const canvas = page.locator('[data-visual-canvas]');
  try {
    expect((await request.put(schema, { headers, data: { fields } })).ok()).toBeTruthy();
    await page.setViewportSize({ width: 1440, height: 970 });
    await login(page);
    for (const [locale, language, title, text] of [
      ['ru', 'Русский', 'Дизайн интерьера', 'Выберите пакет услуг'],
      ['ar', 'العربية', 'تصميم داخلي', 'اختر باقة التصميم'],
    ]) {
      await page.goto(ADMIN_URL + '/content/new?type=page');
      await page.getByRole('button', { name: /^(Language|Язык)$/ }).click({ timeout: 10_000 });
      await page.getByRole('option', { name: language }).click();
      await expect.poll(preferences).toMatchObject({ locale });
      await expect(page.locator('html')).toHaveAttribute('lang', locale);
      await page.locator('#field-title').fill(title);
      await page.getByTestId('open-visual-editor').first().click();
      await expect(canvas).toHaveAttribute('lang', locale);
      await expect(canvas).toHaveAttribute('dir', locale === 'ar' ? 'rtl' : 'ltr');
      await tool('template-page-2').click();
      const pricing = canvas.locator('[data-block="pricing"]');
      await expect(pricing.locator('h2')).toHaveText(text);
      const capture = async (name: string) => {
        if (process.env.VISUAL_SCREENSHOTS) {
          await page.screenshot({
            path: path.join(process.env.VISUAL_SCREENSHOTS, locale + '-' + name + '.png'),
            animations: 'disabled',
          });
        }
      };
      await tool('tab-library').click();
      await tool('template-filter-sections').click();
      await tool('template-search').fill(text);
      await expect(tool('template-section-pricing')).toBeVisible();
      await tool('template-search').fill('');
      await expect(tool('template-section-quote')).toBeVisible();
      await capture('library');
      await tool('tab-design').click();
      await tool('select').selectOption('2');
      await expect(tool('columns-3')).toHaveAttribute('aria-pressed', 'true');
      await capture('desktop');
      await tool('tablet').click();
      await tool('columns-2').click();
      await expect(pricing.locator('[data-visual-grid] > li').first()).toBeVisible();
      await capture('tablet');
      await tool('mobile').click();
      await tool('columns-1').click();
      await expect(tool('columns-1')).toHaveAttribute('aria-pressed', 'true');
      await capture('mobile');
      await tool('background-hex').fill('#efdcba');
      await expect(pricing).toHaveCSS('background-color', 'rgb(239, 220, 186)');
      await tool('background-hex').fill('invalid');
      await expect(tool('background-hex')).toHaveAttribute('aria-invalid', 'true');
      await tool('background-hex').blur();
      await expect(tool('background-hex')).toHaveValue('#EFDCBA');
      await page.setViewportSize({ width: 360, height: 760 });
      for (const panel of [tool('inspector'), tool('sidebar'), tool('editor')]) {
        expect(await panel.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(
          1
        );
      }
      page.once('dialog', (dialog) => dialog.accept());
      await tool('close').click();
      await expect(tool('editor')).toHaveCount(0);
      await page.setViewportSize({ width: 1440, height: 970 });
      await page.locator('#field-title').fill('');
    }
  } finally {
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});
