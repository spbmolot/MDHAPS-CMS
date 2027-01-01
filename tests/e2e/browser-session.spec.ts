import {
  expect,
  test,
  type APIResponse,
  type BrowserContext,
  type Response,
} from '@playwright/test';

import { cookieDelivery, foreignOrigin, foreignSender } from './cookie-control';
import { ADMIN_URL, API_URL } from './env';
import { browserResponseHeaders, login } from './helpers';

const session = API_URL + '/api/auth/session';
const me = API_URL + '/api/auth/me';
const headers = { Origin: new URL(ADMIN_URL).origin, 'X-MDHAPS-Session': '1' };
const names = ['mdhaps-session', '__Host-mdhaps-session'];

async function handle(context: BrowserContext) {
  const sessions = (await context.cookies(API_URL)).filter((c) => names.includes(c.name));
  expect(sessions.length).toBeLessThanOrEqual(1);
  return sessions[0];
}

// Only compare attributes, never put the actual session value in a failed assertion.
async function verifyCookie(response: Response | APIResponse, deleted = false) {
  expect(response.status()).toBe(200);
  const sessionCookies = (await response.headersArray())
    .filter(
      ({ name, value }) =>
        name.toLowerCase() === 'set-cookie' && names.includes(value.split('=')[0])
    )
    .map(({ value }) => value.split(';').map((part) => part.trim()));
  expect(sessionCookies.length).toBe(1);
  const [pair, ...attributes] = sessionCookies[0];
  const flags = attributes.map((part) => part.toLowerCase());
  expect(flags.filter((flag) => flag.startsWith('samesite='))).toEqual(['samesite=strict']);
  expect(flags).toContain('httponly');
  expect(flags).toContain('path=/');
  expect(flags.some((flag) => flag.startsWith('domain='))).toBe(false);
  if (pair.startsWith('__Host-')) expect(flags).toContain('secure');
  const age = Number(flags.find((flag) => flag.startsWith('max-age='))?.split('=')[1]);
  if (deleted) expect(age).toBe(0);
  else expect(age).toBeGreaterThan(0);
}

test('a foreign site cannot read, replace, rotate or end the admin session', async ({
  page,
  context,
}) => {
  await login(page);
  await expect(page.getByTestId('logout-button')).toBeVisible();
  const initial = await handle(context);
  expect(!!initial?.value).toBe(true);
  const outside = await context.newPage();
  const send = await foreignSender(outside);
  for (const [url, method, status] of [
    [me, 'GET', 401],
    [session + '/appearance', 'GET', 403],
    [session + '/login', 'POST', 403],
    [session + '/refresh', 'POST', 403],
    [session + '/change-password', 'POST', 403],
    [session + '/logout', 'POST', 403],
  ] as const) {
    const response = await send(url, method);
    const sent = await response.request().allHeaders();
    if (method === 'POST') expect(sent.origin).toBe(foreignOrigin);
    expect(response.status(), method + ' ' + new URL(url).pathname).toBe(status);
    expect(await response.headerValue('access-control-allow-origin')).toBeNull();
    expect((await response.headerValues('set-cookie')).length).toBe(0);
    expect((await handle(context))?.value === initial.value).toBe(true);
  }
  // Only an HTTP API on this loopback host can share its host-only cookie
  // with a disposable local receiver. External sites keep their real origin.
  const api = new URL(API_URL);
  if (
    api.protocol === 'http:' &&
    api.hostname === '127.0.0.1' &&
    !test.info().project.use.connectOptions
  ) {
    const observed = await cookieDelivery(outside, send, initial.name);
    expect(observed).toEqual({
      sameSite: { session: true },
      crossGet: { session: false },
      crossPost: { session: false },
    });
  }
  await outside.close();
  // Check storage after the server safeguards so a faulty engine still exercises them.
  expect(initial.sameSite).toBe('Strict');
  expect((await page.request.get(me, { headers })).status()).toBe(200);
  await page.getByTestId('logout-button').click();
  await expect(page).toHaveURL(/\/login$/);
  expect(!!(await handle(context))).toBe(false);
});

test('admin keeps credentials out of JavaScript and rotates its server session', async ({
  page,
  context,
}) => {
  await page.addInitScript(() => {
    localStorage.setItem('auth_token', 'obsolete');
    localStorage.setItem('refresh_token', 'obsolete');
  });
  const signedIn = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url() === session + '/login'
  );
  const [response] = await Promise.all([signedIn, login(page)]);
  const body = await response.json();
  await verifyCookie(response);
  if (new URL(API_URL).origin !== headers.Origin) {
    expect(await response.headerValue('access-control-allow-origin')).toBe(headers.Origin);
    expect(await response.headerValue('access-control-allow-credentials')).toBe('true');
  }
  expect(Object.keys(body)).toEqual(['user']);
  await expect(page.getByTestId('logout-button')).toBeVisible();
  expect(
    await page.evaluate(() => [
      localStorage.getItem('auth_token'),
      localStorage.getItem('refresh_token'),
      document.cookie.includes('mdhaps-session='),
    ])
  ).toEqual([null, null, false]);

  const initial = await handle(context);
  expect(initial?.httpOnly).toBe(true);
  expect(initial?.sameSite).toBe('Strict');
  const refresh = session + '/refresh';
  expect((await page.request.post(refresh)).status()).toBe(403);
  // APIRequestContext bypasses the application's Web Lock. Stop dashboard
  // requests before rotating its cookie directly through the session endpoint.
  await page.goto('about:blank');
  await verifyCookie(await page.request.post(refresh, { headers }));
  const rotated = await handle(context);
  expect(rotated?.httpOnly).toBe(true);
  expect(rotated?.sameSite).toBe('Strict');
  expect(rotated?.value !== initial?.value).toBe(true);
  await page.goto(`${ADMIN_URL}/dashboard`);
  await expect(page.getByTestId('logout-button')).toBeVisible();

  // Expire only the access check and its in-lock retry. The actual refresh,
  // cookie rotation and retried /me must go through the running API.
  let expired = 0;
  await page.route(me, async (route) => {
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
  await verifyCookie(await renewal);
  await expect(page.getByTestId('logout-button')).toBeVisible();
  const automatic = await handle(context);
  expect(automatic?.httpOnly).toBe(true);
  expect(automatic?.sameSite).toBe('Strict');
  expect(automatic?.value !== rotated?.value).toBe(true);
  const logout = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url() === session + '/logout'
  );
  await page.getByTestId('logout-button').click();
  await expect(page).toHaveURL(/\/login$/);
  await verifyCookie(await logout, true);
  expect(!!(await handle(context))).toBe(false);
  expect((await page.request.get(me, { headers })).status()).toBe(401);
});
