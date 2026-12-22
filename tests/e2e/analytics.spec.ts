import { expect, test } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, SITE_URL } from './env';
import { login } from './helpers';

// Needs ClickHouse (CLICKHOUSE_HOST) and Meilisearch next to the API; CI starts both
test('visits and searches on the site show up in the admin analytics', async ({ page }) => {
  const word = `analytics${Date.now()}`;
  const collected = () =>
    page.waitForRequest((request) => request.url().endsWith('/api/analytics/collect'));

  // A visitor opens two pages and searches
  let sent = collected();
  await page.goto(SITE_URL);
  await sent;
  sent = collected();
  await page.goto(`${SITE_URL}/blog`);
  await sent;
  const box = page.getByRole('searchbox', { name: 'Search' });
  await box.fill(word);
  await box.press('Enter');
  await expect(page).toHaveURL(/\/search\?q=/);

  await login(page);
  await page.goto(`${ADMIN_URL}/analytics`);
  await expect(page.getByRole('heading', { name: 'Analytics' })).toBeVisible();

  const pages = page.getByRole('region', { name: 'Top pages' });
  // Let the initial pair of ClickHouse requests complete. A reload during
  // the query abandons the response while the server still does the work.
  const views = page.getByTestId('analytics-page-views');
  const searches = page.getByRole('region', { name: 'Searches with no results' });
  let first = true;
  await expect(async () => {
    if (!first) await page.reload();
    first = false;
    await expect(views).toBeVisible();
    await expect(pages.getByText('/blog', { exact: true })).toBeVisible({ timeout: 2_000 });
    await expect(searches.getByText(word)).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 20_000 });

  expect(Number((await views.innerText()).replace(/\D/g, ''))).toBeGreaterThanOrEqual(2);
});

test('weekly reports survive sign-in, navigate by calendar week and keep overview available', async ({
  page,
}) => {
  await page.goto(ADMIN_URL + '/analytics?tab=weekly');
  await page.locator('#email').fill(ADMIN_EMAIL);
  await page.locator('#password').fill(ADMIN_PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/analytics\?tab=weekly/);
  const report = page.getByTestId('analytics-report');
  await expect(report).toBeVisible();
  await expect(page.getByTestId('analytics-print')).toBeVisible();
  await expect(page.getByTestId('analytics-week-newer')).toBeDisabled();
  const range = report.getByRole('heading', { level: 2 }).first();
  const initial = await range.innerText();
  const older = page.waitForResponse((r) => r.url().includes('/api/analytics/weekly?weeks_ago=1'));
  await page.getByTestId('analytics-week-older').click();
  expect((await older).ok()).toBeTruthy();
  await expect(page).toHaveURL(/weeks_ago=1/);
  await expect(range).toBeVisible();
  await expect(range).not.toHaveText(initial);
  await page.getByTestId('analytics-week-newer').click();
  await expect(range).toHaveText(initial);
  await page.getByTestId('analytics-tab-insights').click();
  await expect(page).toHaveURL(/tab=insights/);
  await expect(page.getByTestId('analytics-recommendations')).toBeVisible();
  await page.setViewportSize({ width: 375, height: 812 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.getByTestId('analytics-tab-overview').click();
  await expect(page.getByTestId('analytics-page-views')).toBeVisible();
});
