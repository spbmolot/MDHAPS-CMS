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
  await page.locator('#setting-rules').fill('молот => Молот\nC++ => C Plus Plus');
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
  await expect(page.getByRole('alert')).toContainText('Check 1–100000 characters');

  const title = page.locator('#field-title');
  const draft = 'Молот, молот, молот и молоток';
  await title.fill(draft);
  await page.locator('.ProseMirror').click();
  await page.keyboard.type('C++');
  await check.click();
  const report = page.getByRole('status').filter({ hasText: 'C Plus Plus' });
  await expect(report).toContainText('молот → Молот (×2)');
  await expect(report.getByRole('listitem')).toHaveCount(2);
  await expect(page.getByText(/Check 1–100000 characters/)).toHaveCount(0);
  await expect(title).toHaveValue(draft);
  await expect(page.locator('.ProseMirror')).toHaveText('C++');

  await title.fill('Молот и молоток');
  await expect(report).toHaveCount(0);
  await page.locator('.ProseMirror').fill('C Plus Plus');
  await check.click();
  await expect(page.getByText('No unwanted terms found.')).toBeVisible();

  await page.goto(`${ADMIN_URL}/plugins`);
  await disable.click();
  await expect(enable).toBeVisible();
  await page.goto(`${ADMIN_URL}/content/new?type=post`);
  await expect(title).toBeVisible();
  await expect(check).toHaveCount(0);
});
