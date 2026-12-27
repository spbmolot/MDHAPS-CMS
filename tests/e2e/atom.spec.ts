import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

test('Atom only exposes published posts, even to an admin, and can be disabled', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const stamp = Date.now();
  const published = `atom-post-${stamp}`;
  const draft = `atom-draft-${stamp}`;
  const title = 'Новости & <updates> 🚀';
  for (const [slug, status] of [
    [published, 'published'],
    [draft, 'draft'],
  ]) {
    const created = await request.post(`${API_URL}/api/content/post`, {
      headers,
      data: {
        slug,
        status,
        fields: { title: status === 'draft' ? draft : title, body: 'Atom test' },
      },
    });
    expect(created.status()).toBe(201);
  }

  await login(page);
  await page.goto(`${ADMIN_URL}/plugins`);
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-atom');
  await expect(card).toContainText('GET /api/ext/atom/feed.xml');
  const disable = card.getByRole('button', { name: 'Disable' });
  const enable = card.getByRole('button', { name: 'Enable' });
  if (await disable.isVisible()) await disable.click();
  await expect(enable).toBeVisible();
  await card.getByRole('link', { name: 'Settings' }).click();
  await page.locator('#setting-siteUrl').fill(SITE_URL + '/');
  await page.locator('#setting-title').fill('Atom & News');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Saved');
  await page.goto(`${ADMIN_URL}/plugins`);

  const feed = (admin = false) =>
    page.evaluate(
      async ({ url, auth }) => {
        const response = await fetch(url, { credentials: 'omit', headers: auth });
        const body = await response.text();
        const xml = new DOMParser().parseFromString(body, 'application/xml');
        const first = xml.querySelector('feed > entry');
        return {
          status: response.status,
          type: response.headers.get('content-type'),
          body,
          namespace: xml.documentElement.namespaceURI,
          parseError: xml.querySelector('parsererror')?.textContent ?? null,
          channel: xml.querySelector('feed > title')?.textContent,
          title: first?.querySelector('title')?.textContent,
          link: first?.querySelector('link')?.getAttribute('href'),
          id: first?.querySelector('id')?.textContent,
          date: Date.parse(first?.querySelector('updated')?.textContent || ''),
        };
      },
      { url: API_URL + '/api/ext/atom/feed.xml', auth: admin ? headers : undefined }
    );

  await enable.click();
  await expect(disable).toBeVisible();
  const guest = await feed();
  expect(guest.status).toBe(200);
  expect(guest.type).toContain('application/atom+xml');
  expect(guest.parseError).toBeNull();
  expect(guest.namespace).toBe('http://www.w3.org/2005/Atom');
  expect(guest.channel).toBe('Atom & News');
  expect(guest.title).toBe(title);
  expect(guest.link).toBe(`${SITE_URL}/blog/${published}`);
  expect(guest.id).toMatch(/^urn:uuid:[0-9a-f-]{36}$/);
  expect(guest.date).toBeGreaterThan(0);
  expect(guest.body).not.toContain(draft);
  expect(await feed(true)).toEqual(guest);

  await disable.click();
  await expect(enable).toBeVisible();
  expect((await feed()).status).toBe(404);
  await enable.click();
  await expect(disable).toBeVisible();
  expect(await feed()).toEqual(guest);
  await disable.click();
  await expect(enable).toBeVisible();
});
