import { expect, type APIRequestContext, type BrowserContext, type Page } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL } from './env';

// Mocked API failures must be readable by the same credentialed requests as real responses.
export const browserResponseHeaders = {
  'Access-Control-Allow-Origin': new URL(ADMIN_URL).origin,
  'Access-Control-Allow-Credentials': 'true',
};

export async function grantClipboardPermissions(context: BrowserContext) {
  const engine = context.browser()?.browserType().name();
  // Firefox allows same-origin reads after a copy but rejects explicit grants.
  // Windows WebKit denies readText even with a grant. Observe native writes there.
  if (engine === 'chromium') {
    await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: ADMIN_URL });
  } else if (engine === 'webkit' && process.platform !== 'win32') {
    await context.grantPermissions(['clipboard-read'], { origin: ADMIN_URL });
  }
}

export async function observeClipboardWrites(page: Page) {
  const engine = page.context().browser()?.browserType().name();
  if (engine !== 'webkit' || process.platform !== 'win32') {
    const read = () => page.evaluate(() => navigator.clipboard.readText());
    return async (expected: string[]) => {
      await expect.poll(read).toBe(expected[expected.length - 1]);
    };
  }

  // Windows WebKit can confirm writes but cannot read back the clipboard. Keep the
  // native promise intact so the UI and this assertion both see a rejected write.
  const writes = await page.evaluateHandle(() => {
    const observed: { text: string; completion: Promise<void> }[] = [];
    const write = navigator.clipboard.writeText;
    navigator.clipboard.writeText = function (text) {
      const completion = write.call(this, text);
      observed.push({ text, completion });
      return completion;
    };
    return observed;
  });
  return async (expected: string[]) => {
    const completed = () =>
      writes.evaluate((entries) =>
        Promise.all(
          entries.map(async ({ text, completion }) => {
            await completion;
            return text;
          })
        )
      );
    await expect.poll(completed).toEqual(expected);
  };
}

export async function apiHeaders(
  request: APIRequestContext,
  email = ADMIN_EMAIL,
  password = ADMIN_PASSWORD
) {
  const session = await request.post(API_URL + '/api/auth/login', { data: { email, password } });
  expect(session.ok()).toBeTruthy();
  return { Authorization: 'Bearer ' + (await session.json()).access_token };
}

export async function login(page: Page) {
  await page.goto(`${ADMIN_URL}/login`);
  await page.locator('#email').fill(ADMIN_EMAIL);
  await page.locator('#password').fill(ADMIN_PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/dashboard$/);
}
