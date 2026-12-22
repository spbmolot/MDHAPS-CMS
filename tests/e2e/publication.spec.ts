import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

test('a reserved path cannot be published and a renamed page matches its preview', async ({
  page,
  request,
}) => {
  await login(page);
  const headers = await apiHeaders(request);
  const runtime = await request.get(SITE_URL + '/api/theme-runtime');
  expect(await runtime.json()).toMatchObject({
    theme: 'default',
    reservedSlugs: expect.arrayContaining(['about', 'blog', 'search']),
  });
  await page.goto(ADMIN_URL + '/content/new?type=page');
  await page.locator('#slug').fill('about');
  await expect(page.getByTestId('reserved-slug')).toContainText('/about');
  const slug = 'apiary-' + Date.now();
  await page.locator('#slug').fill(slug);
  await expect(page.getByTestId('reserved-slug')).toBeHidden();
  const base = API_URL + '/api/content/page';
  const fields = { title: 'New page ' + slug, body: 'Test' };
  for (const reserved of ['about', 'blog', 'search']) {
    const result = await request.post(base, {
      headers,
      data: { slug: reserved, fields, status: 'published' },
    });
    expect(result.status()).toBe(409);
  }
  const created = await request.post(base, { headers, data: { slug, fields } });
  expect(created.status()).toBe(201);
  try {
    const url = base + '/' + slug;
    const preview = await request.post(url + '/preview-token', { headers });
    await page.goto(
      SITE_URL + '/' + slug + '?preview_token=' + (await preview.json()).preview_token
    );
    await expect(page.locator('h1')).toHaveText(fields.title);
    expect((await request.post(url + '/publish', { headers })).ok()).toBeTruthy();
    await page.goto(SITE_URL + '/' + slug);
    await expect(page.locator('h1')).toHaveText(fields.title);
    expect((await request.get(SITE_URL + '/missing-' + slug)).status()).toBe(404);
  } finally {
    await request.delete(base + '/' + slug, { headers });
  }
});

test('published blog cards and the article show the same translation and source fallback', async ({
  page,
  request,
}) => {
  test.setTimeout(100_000);
  await login(page);
  const headers = await apiHeaders(request);
  const locale = await request.post(API_URL + '/api/i18n/locales', {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());
  const base = API_URL + '/api/content/post';
  const slug = 'locale-' + Date.now();
  const title = 'Article ' + slug;
  const translated = 'Статья ' + slug;
  expect(
    (
      await request.post(base, {
        headers,
        data: { slug, fields: { title, body: 'Reading', tags: 'art' }, status: 'published' },
      })
    ).status()
  ).toBe(201);
  try {
    const translation = await request.post(
      API_URL + '/api/i18n/content/post/' + slug + '/translations',
      {
        headers,
        data: {
          locale_code: 'ru',
          fields: { title: translated, tags: 'искусство' },
          status: 'published',
        },
      }
    );
    expect(translation.status()).toBe(201);
    for (const path of ['/ru/blog', '/ru', '/ru/blog/' + slug, '/fr/blog', '/fr/blog/' + slug]) {
      await expect(async () => {
        await page.goto(SITE_URL + path);
        await expect(
          page
            .getByRole('heading', {
              name: path.startsWith('/ru') ? translated : title,
              exact: true,
            })
            .first()
        ).toBeVisible({ timeout: 1200 });
      }).toPass({ timeout: 18_000 });
    }
    await page.goto(SITE_URL + '/ru/blog/' + slug);
    await page
      .getByRole('link', { name: /искусство/ })
      .first()
      .click();
    await expect(page).toHaveURL(/\/ru\/blog\?tag=/);
    await expect(page.getByRole('heading', { name: translated, exact: true })).toBeVisible();
  } finally {
    await request.delete(base + '/' + slug, { headers });
  }
});
