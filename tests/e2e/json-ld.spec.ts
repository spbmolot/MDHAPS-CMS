import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

test('JSON-LD describes only published posts, even to an admin, and can be disabled', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const stamp = Date.now();
  const published = `json-ld-post-${stamp}`;
  const draft = `json-ld-draft-${stamp}`;
  const title = 'Новости & </script><b>updates</b> 🚀';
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
          body: 'JSON-LD test',
          author: 'Анна',
          featured_image: '/uploads/cover.png',
        },
      },
    });
    expect(created.status()).toBe(201);
  }

  await login(page);
  await page.goto(`${ADMIN_URL}/plugins`);
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-json-ld');
  await expect(card).toContainText('GET /api/ext/json-ld/post/:slug');
  const disable = card.getByRole('button', { name: 'Disable' });
  const enable = card.getByRole('button', { name: 'Enable' });
  if (await disable.isVisible()) await disable.click();
  await expect(enable).toBeVisible();
  await card.getByRole('link', { name: 'Settings' }).click();
  await page.locator('#setting-siteUrl').fill(SITE_URL + '/');
  await page.locator('#setting-publisher').fill('MDHAPS & Co');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Saved');
  await page.goto(`${ADMIN_URL}/plugins`);

  const markup = (slug: string, admin = false) =>
    page.evaluate(
      async ({ url, auth }) => {
        const response = await fetch(url, { credentials: 'omit', headers: auth });
        return {
          status: response.status,
          type: response.headers.get('content-type'),
          body: await response.text(),
        };
      },
      { url: `${API_URL}/api/ext/json-ld/post/${slug}`, auth: admin ? headers : undefined }
    );

  await enable.click();
  await expect(disable).toBeVisible();
  const guest = await markup(published);
  expect(guest.status).toBe(200);
  expect(guest.type).toContain('application/ld+json');
  expect(guest.body).not.toMatch(/[<>&]/);
  const article = JSON.parse(guest.body);
  expect(article).toMatchObject({
    '@context': 'https://schema.org',
    '@type': 'Article',
    url: `${SITE_URL}/blog/${published}`,
    headline: title,
    image: [`${SITE_URL}/uploads/cover.png`],
    author: { '@type': 'Person', name: 'Анна' },
    publisher: { '@type': 'Organization', name: 'MDHAPS & Co' },
  });
  expect(Date.parse(article.datePublished)).toBeGreaterThan(0);
  expect(Date.parse(article.dateModified)).toBeGreaterThan(0);
  expect(await markup(published, true)).toEqual(guest);

  for (const admin of [false, true]) {
    const hidden = await markup(draft, admin);
    expect(hidden.status).toBe(404);
    expect(hidden.body).not.toContain(draft);
  }

  await disable.click();
  await expect(enable).toBeVisible();
  expect((await markup(published)).status).toBe(404);
});
