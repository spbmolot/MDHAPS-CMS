import { expect, test } from '@playwright/test';

import { ADMIN_URL } from './env';
import { login } from './helpers';

test('brand suggestions use saved rules, recover after an error and leave the draft intact', async ({
  page,
}) => {
  await login(page);
  await page.goto(`${ADMIN_URL}/plugins`);
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-brand-dictionary');
  await card.getByRole('link', { name: 'Settings' }).click();
  await page
    .locator('#setting-rules')
    .fill('молот => Молот\nC++ => C Plus Plus\nR&D => Research\namp => false positive');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Saved');
  await page.goto(`${ADMIN_URL}/plugins`);
  await expect(card).toBeVisible();
  const enable = card.getByRole('button', { name: 'Enable' });
  if (await enable.isVisible()) await enable.click();
  const disable = card.getByRole('button', { name: 'Disable' });
  await expect(disable).toBeVisible();

  await page.goto(`${ADMIN_URL}/content/new?type=post`);
  const check = page.getByRole('button', { name: 'Check brand terms' });
  await check.click();
  const error = page.getByRole('alert').filter({ hasText: 'Check 1–100000 characters' });
  await expect(error).toBeVisible();

  const title = page.locator('#field-title');
  const draft = '#Новости Молот, молот, молот и молоток';
  await title.fill(draft);
  await page.locator('.ProseMirror').click();
  await page.keyboard.press('Control+b');
  await page.keyboard.type('C');
  await page.keyboard.press('Control+b');
  await page.keyboard.type('++ R&D');
  await expect(page.locator('.ProseMirror strong')).toHaveText('C');
  await check.click();
  const report = page.getByRole('status').filter({ hasText: 'C Plus Plus' });
  await expect(report).toContainText('молот → Молот (×2)');
  await expect(report).toContainText('R&D → Research');
  await expect(report.getByRole('listitem')).toHaveCount(3);
  await expect(error).toHaveCount(0);
  await expect(title).toHaveValue(draft);
  await expect(page.locator('.ProseMirror')).toHaveText('C++ R&D');

  await title.fill('Молот и молоток');
  await expect(report).toHaveCount(0);
  await page.locator('.ProseMirror').fill('C Plus Plus');
  await check.click();
  await expect(page.getByText('No unwanted terms found.')).toBeVisible();

  await page.goto(`${ADMIN_URL}/plugins`);
  await disable.click();
  await expect(enable).toBeVisible();
  const capabilities = page.waitForResponse(
    (res) => res.url().endsWith('/api/plugins/capabilities') && res.request().method() === 'GET'
  );
  await page.goto(`${ADMIN_URL}/content/new?type=post`);
  expect((await capabilities).ok()).toBeTruthy();
  await expect(title).toBeVisible();
  await expect(check).toHaveCount(0);
});
