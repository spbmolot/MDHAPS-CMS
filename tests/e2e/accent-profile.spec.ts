import { expect, type Locator, type Page } from '@playwright/test';

import { endpoint, initial, test } from './appearance';
import { ADMIN_URL, SITE_URL } from './env';
import { browserResponseHeaders, login } from './helpers';

const custom = '#008566';

async function focusTab(page: Page) {
  await page.bringToFront();
  // Headless Chromium may keep every page focused.
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
}

async function enterHex(picker: Locator) {
  await picker.locator('.trigger').click();
  await picker.getByLabel('HEX').fill(custom);
  await picker.getByLabel('HEX').press('Escape');
}

async function openProfile(page: Page) {
  await login(page);
  await page.goto(ADMIN_URL + '/profile');
  await expect(page.getByTestId('profile-accent-status')).toHaveAttribute('data-status', 'saved');
  await expect(page.getByTestId('profile-accent-value')).toHaveText(initial);
}

test('the admin and site share profile colors across tabs and fresh sessions', async ({
  page,
  context,
  browser,
  profileColor,
}) => {
  await openProfile(page);
  const site = await context.newPage();
  await site.goto(SITE_URL + '/ru');
  await expect(site.locator('html')).toHaveCSS('--brand', initial);

  await focusTab(page);
  const header = page.locator('header mdhaps-accent');
  await header.locator('.trigger').click();
  await header.locator('.tone').first().click();
  await page.keyboard.press('Escape');
  await expect.poll(profileColor).toBe('#ff612f');
  await expect(page.getByTestId('profile-accent-value')).toHaveText('#FF612F');
  // The cookie signal also works between open tabs on different ports.
  if (
    new URL(ADMIN_URL).hostname === new URL(SITE_URL).hostname &&
    (await site.evaluate(() => Boolean(window.cookieStore)))
  ) {
    await expect(site.locator('html')).toHaveCSS('--brand', '#ff612f');
  }
  await focusTab(site);
  await expect(site.locator('html')).toHaveCSS('--brand', '#ff612f');

  await enterHex(site.locator('mdhaps-accent'));
  await expect.poll(profileColor).toBe(custom);
  await focusTab(page);
  await expect(page.getByTestId('profile-accent-value')).toHaveText(custom);
  await expect(header.getByLabel('HEX')).toHaveValue(custom);

  const fresh = await browser.newPage();
  try {
    await login(fresh);
    await expect(fresh.locator('html')).toHaveCSS('--brand', custom);
  } finally {
    await fresh.close();
  }
  await focusTab(page);
  const picker = page.locator('main mdhaps-accent');
  await picker.locator('.trigger').click();
  await picker.locator('.reset').click();
  await expect.poll(profileColor).toBeNull();
  await focusTab(site);
  await expect(site.locator('html')).toHaveCSS('--brand', '#19bdd0');
});

test('signing out restores the guest color without overwriting the profile', async ({
  page,
  context,
  profileColor,
}) => {
  // Without cookie notifications, returning to the tab still detects login/logout.
  await page.addInitScript(() =>
    Object.defineProperty(window, 'cookieStore', { value: undefined })
  );
  await page.goto(SITE_URL + '/ru');
  await enterHex(page.locator('mdhaps-accent'));
  await expect(page.locator('html')).toHaveCSS('--brand', custom);
  const admin = await context.newPage();
  await login(admin);
  await focusTab(page);
  await expect(page.locator('html')).toHaveCSS('--brand', initial);
  await focusTab(admin);
  await admin.getByTestId('logout-button').click();
  await expect(admin).toHaveURL(ADMIN_URL + '/login');
  await focusTab(page);
  await expect(page.locator('html')).toHaveCSS('--brand', custom);
  expect(await profileColor()).toBe(initial);
});

test('a failed profile save can be retried without reselecting the color', async ({
  page,
  profileColor,
}) => {
  await openProfile(page);
  await page.route(endpoint, (route) =>
    route.request().method() === 'PATCH'
      ? route.fulfill({ status: 503, headers: browserResponseHeaders, json: {} })
      : route.continue()
  );
  await enterHex(page.locator('main mdhaps-accent'));
  const status = page.getByTestId('profile-accent-status');
  await expect(status).toHaveAttribute('data-status', 'error');
  expect(await profileColor()).toBe(initial);
  await page.unroute(endpoint);
  await page.getByTestId('profile-accent').getByRole('button', { name: 'Retry' }).click();
  await expect(status).toHaveAttribute('data-status', 'saved');
  expect(await profileColor()).toBe(custom);
});

test('rapid choices during a slow save keep the last color', async ({ page, profileColor }) => {
  await openProfile(page);
  const picker = page.locator('main mdhaps-accent');
  const writes: string[] = [];
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(endpoint, async (route) => {
    if (route.request().method() === 'PATCH') {
      writes.push(route.request().postDataJSON().accent_color);
      if (writes.length === 1) await gate;
    }
    await route.continue();
  });

  try {
    await picker.locator('.trigger').click();
    await picker.locator('.tone').first().click();
    await expect.poll(() => writes.length).toBe(1);
    await picker.locator('.tone').nth(1).click();
    await picker.getByLabel('HEX').fill(custom);
    await expect(page.getByTestId('profile-accent-value')).toHaveText(custom);
    await expect(page.getByTestId('profile-accent-status')).toHaveAttribute(
      'data-status',
      'saving'
    );
  } finally {
    release();
  }
  await expect(page.getByTestId('profile-accent-status')).toHaveAttribute('data-status', 'saved');
  expect(writes).toEqual(['#ff612f', custom]);
  expect(await profileColor()).toBe(custom);
});
