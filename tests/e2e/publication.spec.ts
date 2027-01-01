import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

// TLS terminates at the reverse proxy. A second network hop to the HTTP
// listener during locale routing would incorrectly try to speak TLS to it.
const behindProxy = {
  headers: {
    'X-Forwarded-Proto': 'https',
    'X-Forwarded-Host': 'site.example.test',
    'Accept-Language': 'en',
  },
  maxRedirects: 0,
};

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
    const previewUrl =
      SITE_URL + '/' + slug + '?preview_token=' + (await preview.json()).preview_token;
    const privatePage = await request.get(previewUrl, behindProxy);
    expect(privatePage.status()).toBe(200);
    expect(privatePage.headers()['cache-control']).toContain('no-store');
    expect(privatePage.headers()['referrer-policy']).toBe('no-referrer');
    expect(privatePage.headers()['x-robots-tag']).toContain('noindex');
    const hidden = await request.get(SITE_URL + '/' + slug, behindProxy);
    expect(hidden.status()).toBe(404);
    expect(hidden.headers()['cache-control']).toContain('no-store');
    await page.goto(previewUrl);
    await expect(page.locator('h1')).toHaveText(fields.title);
    expect((await request.post(url + '/publish', { headers })).ok()).toBeTruthy();
    const published = await page.goto(SITE_URL + '/' + slug);
    expect(published?.status()).toBe(200);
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
    const article = SITE_URL + '/blog/' + slug;
    const response = await request.get(article, behindProxy);
    expect(response.status()).toBe(200);
    expect(await response.text()).toContain(title);
    expect((await request.get(article + '%2Fextra', behindProxy)).status()).toBe(404);
    const query = '?from=a%2Fb&tag=one&tag=two';
    const localized = await request.get(article + query, {
      ...behindProxy,
      headers: { ...behindProxy.headers, 'Accept-Language': 'ru' },
    });
    expect(localized.status()).toBe(302);
    expect(localized.headers().location).toBe('/ru/blog/' + slug + query);
    // Client-side navigation asks for the current route even on a first visit.
    const flight = await request.get(article + '?_rsc=', {
      ...behindProxy,
      headers: { ...behindProxy.headers, 'Accept-Language': 'ru', RSC: '1' },
    });
    expect(flight.status()).toBe(200);
    expect(flight.headers()['content-type']).toContain('text/x-component');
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

for (const type of ['page', 'post']) {
  test(`missing HTML cannot mask a new or republished ${type}`, async ({ request }) => {
    const headers = await apiHeaders(request);
    const slug = `publish-${type}-${Date.now()}`;
    const base = API_URL + '/api/content/' + type;
    const api = base + '/' + slug;
    const site = SITE_URL + (type === 'post' ? '/blog/' : '/') + slug;
    const original = 'Original ' + slug;
    const revised = 'Revised ' + slug;

    // A positive ISR entry is invalidated asynchronously. Wait for that job,
    // never retry the first public request after publishing a missing page.
    async function waitForInvalidation() {
      await expect
        .poll(
          async () => {
            const response = await request.get(API_URL + '/api/health/operations', { headers });
            expect(response.status()).toBe(200);
            return (await response.json()).jobs.theme;
          },
          { timeout: 15_000 }
        )
        .toMatchObject({ enabled: true, pending: 0 });
    }

    async function missing() {
      const response = await request.get(site, behindProxy);
      expect(response.status()).toBe(404);
      expect(response.headers()['cache-control']).toContain('no-store');
      const html = await response.text();
      expect(html.includes(original) || html.includes(revised)).toBe(false);
    }

    async function publish(title: string) {
      expect((await request.post(api + '/publish', { headers })).ok()).toBeTruthy();
      const first = await request.get(site, behindProxy);
      expect(first.status()).toBe(200);
      expect((await first.text()).includes(title)).toBe(true);
      await waitForInvalidation();
      // Prime the published entry once the background job has finished.
      const warm = await request.get(site, behindProxy);
      expect(warm.status()).toBe(200);
      expect((await warm.text()).includes(title)).toBe(true);
    }

    const created = await request.post(base, {
      headers,
      data: { slug, fields: { title: original, body: 'Original text' } },
    });
    expect(created.status()).toBe(201);
    try {
      await waitForInvalidation();
      await missing();
      await publish(original);
      expect((await request.post(api + '/unpublish', { headers })).ok()).toBeTruthy();
      await waitForInvalidation();
      await missing();
      const update = await request.put(api, {
        headers,
        data: { fields: { title: revised, body: 'Private draft' } },
      });
      expect(update.ok()).toBeTruthy();
      await waitForInvalidation();
      await missing();
      await publish(revised);
    } finally {
      expect((await request.delete(api, { headers })).ok()).toBeTruthy();
    }
    await waitForInvalidation();
    await missing();
    await missing();
  });
}
