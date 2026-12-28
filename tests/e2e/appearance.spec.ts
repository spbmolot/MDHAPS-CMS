import { expect, type Page } from '@playwright/test';

import { endpoint, initial, test } from './appearance';
import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

// Profile preferences also cover admin-only languages, but public navigation
// is limited to the languages enabled by the site administrator.
const addedLocales: string[] = [];
test.beforeAll(async ({ request }) => {
  const headers = await apiHeaders(request);
  for (const [code, name, native_name] of [
    ['ru', 'Russian', 'Русский'],
    ['ar', 'Arabic', 'العربية'],
    ['de', 'German', 'Deutsch'],
  ]) {
    const response = await request.post(API_URL + '/api/i18n/locales', {
      headers,
      data: { code, name, native_name, direction: code === 'ar' ? 'rtl' : 'ltr' },
    });
    expect([201, 409]).toContain(response.status());
    if (response.status() === 201) addedLocales.push(code);
  }
});
test.afterAll(async ({ request }) => {
  const headers = await apiHeaders(request);
  for (const code of addedLocales)
    expect
      .soft((await request.delete(API_URL + '/api/i18n/locales/' + code, { headers })).status())
      .toBe(204);
});

async function openProfile(page: Page) {
  await login(page);
  await page.goto(ADMIN_URL + '/profile');
  await expect(page.getByTestId('profile-accent-status')).toHaveAttribute('data-status', 'saved');
}

async function focus(page: Page) {
  await page.bringToFront();
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
}

async function siteLanguage(page: Page, name: string) {
  const header = page.locator('header');
  await header.locator('button[aria-haspopup=listbox]').click();
  await header.getByRole('option', { name, exact: true }).click();
}

test('profile and site share mode and language, preserving the URL, color and guest settings', async ({
  page,
  context,
  browser,
  preferences,
}) => {
  const path = '/blog?tag=design&page=1#topics';
  const site = await context.newPage();
  await site.goto(SITE_URL + '/ru' + path);
  await site.getByRole('button', { name: 'Переключиться на тёмную тему' }).click();
  await expect(site.locator('html')).toHaveClass(/\bdark\b/);
  await expect(site.locator('html')).toHaveAttribute('lang', 'ru');

  await openProfile(page);
  await page.getByTestId('profile-theme-light').click();
  await page.getByTestId('profile-language').selectOption('en');
  await expect.poll(preferences).toEqual({ locale: 'en', theme: 'light', accent_color: initial });
  await focus(site);
  await expect(site).toHaveURL(SITE_URL + path);
  await expect(site.locator('html')).not.toHaveClass(/\bdark\b/);
  await expect(site.locator('html')).toHaveCSS('--brand', initial);

  await site.getByRole('button', { name: 'Switch to dark theme' }).click();
  await siteLanguage(site, 'العربية');
  await expect.poll(preferences).toEqual({ locale: 'ar', theme: 'dark', accent_color: initial });
  await expect(site).toHaveURL(SITE_URL + '/ar' + path);
  await expect(site.locator('html')).toHaveAttribute('dir', 'rtl');
  await focus(page);
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar');
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.locator('html')).toHaveClass(/\bdark\b/);
  await expect(page.getByTestId('profile-language')).toHaveValue('ar');
  await expect(page.getByTestId('profile-theme-dark')).toHaveAttribute('aria-pressed', 'true');

  const fresh = await browser.newPage();
  try {
    await openProfile(fresh);
    await expect(fresh.locator('html')).toHaveAttribute('lang', 'ar');
    await expect(fresh.locator('html')).toHaveClass(/\bdark\b/);
  } finally {
    await fresh.close();
  }
  await page.getByTestId('profile-theme-light').click();
  await expect.poll(preferences).toMatchObject({ theme: 'light' });
  await page.getByTestId('logout-button').click();
  await expect(page).toHaveURL(ADMIN_URL + '/login');
  await focus(site);
  await expect(site).toHaveURL(SITE_URL + '/ru' + path);
  await expect(site.locator('html')).toHaveClass(/\bdark\b/);
  await expect.poll(preferences).toEqual({ theme: 'light', locale: 'ar', accent_color: initial });
});

test('concurrent language and theme edits in separate tabs do not replace other settings', async ({
  page,
  context,
  preferences,
}) => {
  await openProfile(page);
  const site = await context.newPage();
  await site.goto(SITE_URL + '/ru');
  await expect(site.locator('html')).toHaveCSS('--brand', initial);
  const writes: unknown[] = [];
  let resume!: () => void;
  const gate = new Promise<void>((resolve) => {
    resume = resolve;
  });
  await page.route(endpoint, async (route) => {
    if (route.request().method() === 'PATCH') {
      writes.push(route.request().postDataJSON());
      await gate;
    }
    await route.continue();
  });
  try {
    await page.getByTestId('profile-theme-dark').click();
    await expect.poll(() => writes.length).toBe(1);
    expect(writes[0]).toEqual({ theme: 'dark', profile_key: expect.any(String) });
    await siteLanguage(site, 'Deutsch');
    await expect.poll(preferences).toEqual({ theme: null, locale: 'de', accent_color: initial });
  } finally {
    resume();
  }
  await expect.poll(preferences).toEqual({ theme: 'dark', locale: 'de', accent_color: initial });
  await expect(page.locator('html')).toHaveAttribute('lang', 'de');
  await expect(site).toHaveURL(SITE_URL + '/de');
  await focus(site);
  await expect(site.locator('html')).toHaveClass(/\bdark\b/);
});
