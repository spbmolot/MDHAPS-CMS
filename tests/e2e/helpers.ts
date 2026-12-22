import { expect, type APIRequestContext, type Page } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL } from './env';

// Mocked API failures must be readable by the same credentialed requests as real responses.
export const browserResponseHeaders = {
  'Access-Control-Allow-Origin': new URL(ADMIN_URL).origin,
  'Access-Control-Allow-Credentials': 'true',
};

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
