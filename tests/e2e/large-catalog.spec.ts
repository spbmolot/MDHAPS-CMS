import { test, expect } from '@playwright/test';

import { ADMIN_URL, SITE_URL } from './env';
import { login } from './helpers';
import { watchPrefetch } from './next-prefetch';

test('multilingual archive, previous article and large editor lists', async ({ page }) => {
  test.skip(!process.env.E2E_SCALE, 'Requires the large_catalog.py fixture');
  test.setTimeout(210_000);
  const legacy = process.env.E2E_SCALE === 'baseline';
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const beforeLeaving = watchPrefetch(page, errors);
  // A server-rendered headline can appear before hydration schedules any
  // prefetches. The theme toggle is enabled only after the client is ready.
  const themeToggle = page
    .getByRole('banner')
    .getByRole('button')
    .filter({ has: page.locator('svg.lucide-moon, svg.lucide-sun') });
  const checkWidth = async () => {
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      page.viewportSize()!.width
    );
  };
  const shot = async (name: string) => {
    if (process.env.PROFILE_DATA)
      await page.screenshot({
        path: process.env.PROFILE_DATA + '/' + process.env.E2E_SCALE + '-' + name + '.png',
        animations: 'disabled',
      });
  };
  for (const code of ['ru', 'ar', 'ja', 'en', 'zh', 'hi', 'pt', 'fr', 'es', 'de']) {
    await beforeLeaving();
    const start = Date.now();
    const r = await page.goto(SITE_URL + '/' + code + '/blog/garden-00002');
    expect(r?.status()).toBe(200);
    await expect(page.locator('article h1')).toContainText('00002');
    const nav = page.locator('article nav a[href$="/blog/garden-00001"]');
    console.log('article', code, Date.now() - start, 'ms, older links', await nav.count());
    if (!legacy) {
      await expect(nav).toHaveCount(1);
      await expect(themeToggle).toBeEnabled();
    }
    if (code === 'ar') {
      await page.setViewportSize({ width: 375, height: 812 });
      await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
      await checkWidth();
      await shot('rtl');
    }
    if (legacy && code === 'ja') break;
  }
  const missing = await page.request.get(SITE_URL + '/ru/blog/missing-article');
  expect(missing.status()).toBe(404);
  if (!legacy && process.env.E2E_SCALE_SEARCH === '1') {
    await beforeLeaving();
    await page.goto(SITE_URL + '/ru/search?q=' + encodeURIComponent('Городской сад'));
    await expect(page.getByText(/1\s?000\+/)).toBeVisible();
    await expect(page.locator('main a[href*="/blog/garden-"]').first()).toBeVisible();
    await expect(themeToggle).toBeEnabled();
    await checkWidth();
  }
  await page.setViewportSize({ width: 1440, height: 960 });
  const activity =
    !legacy &&
    page.waitForResponse(
      (response) => response.url().includes('/api/admin/activity?') && response.ok()
    );
  await beforeLeaving();
  await login(page);
  await expect(page.getByTestId('dashboard-content-total')).toBeVisible();
  if (activity) {
    // The seed spans ~17 days, so the monthly count depends on local midnight.
    const stats = await (await activity).json();
    expect(stats.total).toBe(5000);
    expect(stats.days.reduce((sum: number, n: number) => sum + n, 0)).toBeGreaterThan(100);
    await expect(page.getByTestId('activity-month')).toHaveText(String(stats.month));
  }
  await shot('dashboard');
  if (!legacy) {
    await beforeLeaving();
    await page.goto(ADMIN_URL + '/content?type=post');
    await page.getByRole('main').getByRole('searchbox').fill('garden-00001');
    await expect(page.getByText('City garden · 00001', { exact: true })).toBeVisible();
  }
  await beforeLeaving();
  await page.goto(ADMIN_URL + '/translations');
  await expect(page.getByTestId('translation-count-missing')).toHaveText(/9\D?000/, {
    timeout: 45000,
  });
  await shot('translations');
  if (!legacy) {
    await page.getByTestId('translation-page').fill('200');
    await page.getByTestId('translation-page').press('Enter');
    await expect(page.getByText('City garden · 00001', { exact: true }).first()).toBeVisible();
    await page.setViewportSize({ width: 375, height: 812 });
    await checkWidth();
    await shot('matrix-phone');
    await page.getByTestId('translation-cell-garden-00001-ar').click();
    await expect(page.getByTestId('translation-details')).toBeVisible();
    await checkWidth();
    await beforeLeaving();
    await page.goto(ADMIN_URL + '/calendar');
    await expect(page.getByTestId('calendar-queue-next')).toBeVisible();
    await checkWidth();
    await shot('calendar-phone');
    await beforeLeaving();
    await page.goto(ADMIN_URL + '/sandbox');
    await page.getByTestId('sandbox-filter').fill('garden-0000');
    await expect(page.getByTestId('sandbox-count')).toContainText(/\b9\b/);
    await checkWidth();
    await beforeLeaving();
    await page.goto(ADMIN_URL + '/audit');
    await expect(page.getByTestId('audit-findings')).toBeVisible({ timeout: 120000 });
    await checkWidth();
  }
  expect(errors).toEqual([]);
});
