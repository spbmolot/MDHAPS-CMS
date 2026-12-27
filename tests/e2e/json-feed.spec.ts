import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

test('JSON Feed only exposes published posts, even to an admin, and can be disabled', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const stamp = Date.now();
  const published = `json-feed-post-${stamp}`;
  const draft = `json-feed-draft-${stamp}`;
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
        fields: {
          title: status === 'draft' ? draft : title,
          excerpt: status === 'draft' ? draft : 'Short summary',
          body: status === 'draft' ? draft : '<p>JSON Feed <strong>test</strong></p>',
        },
      },
    });
    expect(created.status()).toBe(201);
  }

  await login(page);
  await page.goto(`${ADMIN_URL}/plugins`);
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-json-feed');
  await expect(card).toContainText('GET /api/ext/json-feed/feed.json');
  const disable = card.getByRole('button', { name: 'Disable' });
  const enable = card.getByRole('button', { name: 'Enable' });
  if (await disable.isVisible()) await disable.click();
  await expect(enable).toBeVisible();
  const feedUrl = API_URL + '/api/ext/json-feed/feed.json';
  await card.getByRole('link', { name: 'Settings' }).click();
  await page.locator('#setting-siteUrl').fill(SITE_URL + '/');
  await page.locator('#setting-title').fill('JSON & News');
  await page.locator('#setting-feedUrl').fill(feedUrl);
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Saved');
  await page.goto(`${ADMIN_URL}/plugins`);

  const feed = (admin = false) =>
    page.evaluate(
      async ({ url, auth }) => {
        const response = await fetch(url, { credentials: 'omit', headers: auth });
        const body = await response.text();
        return {
          status: response.status,
          type: response.headers.get('content-type'),
          body,
        };
      },
      { url: feedUrl, auth: admin ? headers : undefined }
    );

  await enable.click();
  await expect(disable).toBeVisible();
  const guest = await feed();
  expect(guest.status).toBe(200);
  expect(guest.type).toContain('application/feed+json');
  const data = JSON.parse(guest.body);
  expect(data.version).toBe('https://jsonfeed.org/version/1.1');
  expect(data.title).toBe('JSON & News');
  expect(data.home_page_url).toBe(`${SITE_URL}/blog`);
  expect(data.feed_url).toBe(feedUrl);
  const link = `${SITE_URL}/blog/${published}`;
  const { id, date_published, ...first } = data.items[0];
  expect(id).toBeTruthy();
  expect(first).toEqual({
    url: link,
    title,
    content_text: 'JSON Feed test',
    summary: 'Short summary',
  });
  expect(Date.parse(date_published)).toBeGreaterThan(0);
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
