import { expect, type Page } from '@playwright/test';

import { endpoint, initial, test } from './appearance';
import { ADMIN_URL } from './env';
import { browserResponseHeaders, login } from './helpers';

async function openAdmin(page: Page, path = '/profile') {
  await login(page);
  await page.goto(ADMIN_URL + path);
  await expect(page.getByRole('button', { name: 'Language', exact: true })).toBeEnabled();
}

async function arabic(page: Page) {
  await page.getByRole('button', { name: 'Language', exact: true }).click();
  await page.getByRole('option', { name: 'العربية' }).click();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
}

test('dashboard controls wait for the profile and a failed initial read is recoverable', async ({
  page,
  preferences,
}) => {
  await login(page);
  await page.route(endpoint, (route) =>
    route.fulfill({ status: 503, headers: browserResponseHeaders, json: {} })
  );
  await page.goto(ADMIN_URL + '/transfer');
  const error = page.getByTestId('preference-error');
  await expect(error.getByRole('alert')).toBeVisible();
  const language = page.getByRole('button', { name: 'Language', exact: true });
  const theme = page.getByRole('button', { name: /Switch to (light|dark) theme/ });
  await expect(language).toBeDisabled();
  await expect(theme).toBeDisabled();
  await expect(page.locator('header mdhaps-accent')).toHaveCount(0);
  await page.unroute(endpoint);
  await error.getByRole('button').click();
  await expect(error).toHaveCount(0);
  await expect(language).toBeEnabled();
  await expect(theme).toBeEnabled();
  await expect(page.locator('header mdhaps-accent')).toBeVisible();
  expect(await preferences()).toEqual({ accent_color: initial, theme: null, locale: null });
});

test('lost language request is checked and retried once with the previous value', async ({
  page,
  preferences,
}) => {
  await openAdmin(page, '/transfer');
  const events: string[] = [];
  await page.route(endpoint, async (route) => {
    const req = route.request();
    if (req.method() === 'PATCH') {
      const { locale, expected } = req.postDataJSON();
      expect(locale).toBe('ar');
      if (!events.length) {
        expect(expected).toBeUndefined();
        events.push('lost');
        return route.abort('failed');
      }
      expect(expected).toEqual({ locale: null });
      events.push('conditional');
    } else if (req.method() === 'GET' && events.length === 1) events.push('read');
    return route.continue();
  });
  await arabic(page);
  await expect.poll(preferences).toMatchObject({ locale: 'ar' });
  await expect(page.getByTestId('preference-error')).toHaveCount(0);
  expect(events).toEqual(['lost', 'read', 'conditional']);
});

test('a saved choice with a lost reply is acknowledged without a second write', async ({
  page,
  preferences,
}) => {
  await openAdmin(page);
  let writes = 0;
  let checks = 0;
  await page.route(endpoint, async (route) => {
    if (route.request().method() === 'PATCH') {
      writes++;
      const saved = await route.fetch();
      expect(saved.status()).toBe(200);
      return route.abort('failed');
    }
    if (writes) checks++;
    return route.continue();
  });
  await page.getByTestId('profile-theme-dark').click();
  await expect.poll(() => checks).toBeGreaterThan(0);
  await expect(page.getByTestId('profile-accent-status')).toHaveAttribute('data-status', 'saved');
  expect(await preferences()).toMatchObject({ theme: 'dark' });
  expect(writes).toBe(1);
});

test('a different account after a network failure never receives the previous choice', async ({
  page,
  preferences,
}) => {
  await openAdmin(page);
  let writes = 0;
  await page.route(endpoint, (route) => {
    if (route.request().method() === 'PATCH') {
      writes++;
      return route.abort('failed');
    }
    if (!writes) return route.continue();
    return route.fulfill({
      headers: browserResponseHeaders,
      json: { profile_key: 'a'.repeat(64), locale: 'de', accent_color: initial, theme: 'light' },
    });
  });
  await page.getByTestId('profile-theme-dark').click();
  await expect(page.locator('html')).toHaveAttribute('lang', 'de');
  await expect(page.getByTestId('profile-theme-light')).toHaveAttribute('aria-pressed', 'true');
  expect(writes).toBe(1);
  expect(await preferences()).toMatchObject({ theme: null, locale: null });
});

test('a competing choice survives both recovery and an unrelated edit', async ({
  page,
  preferences,
}) => {
  await openAdmin(page);
  const writes: string[][] = [];
  await page.route(endpoint, async (route) => {
    const req = route.request();
    if (req.method() !== 'PATCH') return route.continue();
    const { profile_key, ...change } = req.postDataJSON();
    writes.push(Object.keys(change));
    if (writes.length === 1) {
      const changed = await route.fetch({ postData: { profile_key, locale: 'fr' } });
      expect(changed.status()).toBe(200);
      return route.abort('failed');
    }
    return route.continue();
  });
  await page.getByTestId('profile-language').selectOption('ar');
  const status = page.getByTestId('profile-accent-status');
  await expect(status).toHaveAttribute('data-status', 'error');
  await expect(page.getByTestId('preference-error')).toHaveCount(0);
  expect(writes).toEqual([['locale']]);
  await page.getByTestId('profile-theme-dark').click();
  await expect.poll(preferences).toMatchObject({ locale: 'fr', theme: 'dark' });
  await expect(status).toHaveAttribute('data-status', 'error');
  expect(writes).toEqual([['locale'], ['theme']]);
});

test('repeated transport failure leaves a visible manual retry in the RTL dashboard', async ({
  page,
  preferences,
}) => {
  await openAdmin(page, '/transfer');
  let writes = 0;
  await page.route(endpoint, (route) => {
    if (route.request().method() !== 'PATCH') return route.continue();
    writes++;
    return route.abort('failed');
  });
  await arabic(page);
  await page.setViewportSize({ width: 360, height: 820 });
  const banner = page.getByTestId('preference-error');
  await expect(banner.getByRole('alert')).toBeVisible();
  await expect(banner.getByRole('button')).toBeInViewport();
  expect(await page.locator('html').evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(360);
  expect(writes).toBe(2);
  expect(await preferences()).toMatchObject({ locale: null });
  await page.unroute(endpoint);
  await banner.getByRole('button').click();
  await expect(banner).toHaveCount(0);
  await expect.poll(preferences).toMatchObject({ locale: 'ar' });
});
