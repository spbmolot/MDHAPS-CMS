import { expect, test } from '@playwright/test';

import { ADMIN_URL, SITE_URL } from './env';
import { login } from './helpers';

test('section finder shares the sidebar, accepts keyboard input and protects form shortcuts', async ({
  page,
}) => {
  await login(page);
  await expect(page.getByTestId('dashboard-content-total')).toBeVisible();
  await page.keyboard.press('Control+k');
  const finder = page.getByRole('dialog', { name: 'Go to a section' });
  const query = finder.getByRole('combobox');
  await expect(query).toBeFocused();
  await query.fill('not-a-section');
  await expect(finder.getByRole('status')).toBeVisible();
  await query.fill('profi');
  await expect(finder.getByRole('option', { name: 'Profile' })).toHaveAttribute(
    'aria-selected',
    'true'
  );
  await query.press('Enter');
  await expect(page).toHaveURL(ADMIN_URL + '/profile');
  await expect(finder).toBeHidden();
  await page.locator('main input[type=password]').first().focus();
  await page.keyboard.press('Control+k');
  await expect(finder).toBeHidden();
  await page.getByRole('button', { name: 'Go to a section' }).click();
  await expect(query).toHaveValue('');
  await query.press('Escape');
  await expect(finder).toBeHidden();
});

test('narrow screens keep admin navigation and reading pages within the viewport', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await login(page);
  const menu = page.getByRole('button', { name: 'Open menu' });
  await menu.click();
  const nav = page.getByRole('dialog').getByRole('navigation');
  await expect(nav.getByRole('link', { name: 'Media', exact: true })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(nav).toBeHidden();
  await expect(menu).toBeFocused();
  await menu.click();
  await nav.getByRole('link', { name: 'Content', exact: true }).click();
  await expect(page).toHaveURL(ADMIN_URL + '/content');
  await expect(page.getByRole('main').getByRole('heading').first()).toBeVisible();
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
  expect(await fits()).toBe(true);
  for (const route of ['/ru', '/ru/blog', '/ru/search']) {
    const response = await page.goto(SITE_URL + route);
    expect(response?.status()).toBe(200);
    await expect(page.getByRole('main')).toBeVisible();
    expect(await fits()).toBe(true);
  }
});

test('personal accent supports presets, HEX, keyboard dismissal and reset', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 740 });
  for (const url of [SITE_URL + '/ru', ADMIN_URL + '/login']) {
    await page.goto(url);
    const picker = page.locator('mdhaps-accent');
    const button = picker.locator('.trigger');
    const menu = picker.locator('.menu');
    const accent = () =>
      page.evaluate(() => document.documentElement.style.getPropertyValue('--brand'));
    await button.click();
    await expect(menu).toBeInViewport({ ratio: 1 });
    const tones = picker.locator('.tone');
    await expect(tones).toHaveCount(10);
    await page.emulateMedia({ forcedColors: 'active' });
    const colors = await tones.evaluateAll((buttons) =>
      buttons.map((tone) => getComputedStyle(tone, '::before').backgroundColor)
    );
    expect(new Set(colors).size).toBe(10);
    await page.emulateMedia({ forcedColors: 'none' });
    await tones.first().click();
    await expect.poll(accent).toBe('#ff612f');
    await page.keyboard.press('Escape');
    await expect(menu).toBeHidden();
    await expect(button).toBeFocused();
    await button.click();
    const hex = picker.getByLabel('HEX');
    await hex.fill('#xyz');
    await expect(hex).toHaveAttribute('aria-invalid', 'true');
    await expect.poll(accent).toBe('#ff612f');
    await hex.fill('#008566');
    await expect.poll(accent).toBe('#008566');
    await page.reload();
    await expect.poll(accent).toBe('#008566');
    await button.click();
    await picker.locator('.reset').click();
    await expect.poll(accent).toBe('#19bdd0');
  }

  // A nested picker handles the first Escape. The enclosing dialog handles the next.
  await page.evaluate(() => {
    const dialog = document.createElement('dialog');
    dialog.id = 'accent-dialog';
    dialog.append(document.createElement('mdhaps-accent'));
    document.body.append(dialog);
    dialog.showModal();
  });
  const dialog = page.locator('#accent-dialog');
  await dialog.locator('.trigger').click();
  await dialog.locator('.tone').first().click();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeVisible();
  await expect(dialog.locator('.menu')).toBeHidden();
  await expect(dialog.locator('.trigger')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
});
