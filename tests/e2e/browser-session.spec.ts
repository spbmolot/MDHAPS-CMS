import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { browserResponseHeaders, login } from './helpers';

test('admin keeps credentials out of JavaScript and rotates its server session', async ({
  page,
  context,
}) => {
  await page.addInitScript(() => {
    localStorage.setItem('auth_token', 'obsolete');
    localStorage.setItem('refresh_token', 'obsolete');
  });
  const signedIn = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url() === API_URL + '/api/auth/session/login'
  );
  const [body] = await Promise.all([signedIn.then((response) => response.json()), login(page)]);
  expect(Object.keys(body)).toEqual(['user']);
  await expect(page.getByTestId('logout-button')).toBeVisible();
  expect(
    await page.evaluate(() => [
      localStorage.getItem('auth_token'),
      localStorage.getItem('refresh_token'),
      document.cookie.includes('mdhaps-session='),
    ])
  ).toEqual([null, null, false]);

  const handle = async () =>
    (await context.cookies(API_URL)).find((cookie) => cookie.name.endsWith('mdhaps-session'));
  const initial = await handle();
  expect(initial).toMatchObject({ httpOnly: true, sameSite: 'Strict' });
  const refresh = API_URL + '/api/auth/session/refresh';
  expect((await page.request.post(refresh)).status()).toBe(403);
  const headers = { Origin: new URL(ADMIN_URL).origin, 'X-MDHAPS-Session': '1' };
  // APIRequestContext bypasses the application's Web Lock. Stop dashboard
  // requests before rotating its cookie directly through the session endpoint.
  await page.goto('about:blank');
  expect((await page.request.post(refresh, { headers })).status()).toBe(200);
  const rotated = await handle();
  expect(rotated).toBeDefined();
  expect(rotated?.value).not.toBe(initial?.value);
  await page.goto(`${ADMIN_URL}/dashboard`);
  await expect(page.getByTestId('logout-button')).toBeVisible();

  // Expire only the access check and its in-lock retry. The actual refresh,
  // cookie rotation and retried /me must go through the running API.
  let expired = 0;
  await page.route(API_URL + '/api/auth/me', async (route) => {
    if (route.request().method() === 'GET' && expired < 2) {
      expired++;
      return route.fulfill({ status: 401, headers: browserResponseHeaders, json: {} });
    }
    return route.continue();
  });
  const renewal = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url() === refresh
  );
  await page.reload();
  expect((await renewal).status()).toBe(200);
  await expect(page.getByTestId('logout-button')).toBeVisible();
  const automatic = await handle();
  expect(automatic).toBeDefined();
  expect(automatic?.value).not.toBe(rotated?.value);
  await page.getByTestId('logout-button').click();
  await expect(page).toHaveURL(/\/login$/);
  expect(await handle()).toBeUndefined();
  expect((await page.request.get(API_URL + '/api/auth/me', { headers })).status()).toBe(401);
});
