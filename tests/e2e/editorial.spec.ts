import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, browserResponseHeaders, login } from './helpers';

test('recover the next edition, review, preview and release a post and translation together', async ({
  page,
  request,
  context,
}, info) => {
  test.setTimeout(180_000);
  await login(page);
  const headers = await apiHeaders(request);
  const id = Date.now();
  const slug = 'proof-' + id;
  const current = 'Original ' + id;
  const revised = 'Manuscript' + id;
  const api = API_URL + '/api/content/post';
  const url = SITE_URL + '/blog/' + slug;
  const translation = API_URL + '/api/i18n/content/post/' + slug + '/translations';
  const locale = await request.post(API_URL + '/api/i18n/locales', {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());
  expect(
    (
      await request.post(api, {
        headers,
        data: {
          slug,
          status: 'published',
          fields: { title: current, body: '<p>First edition</p>' },
        },
      })
    ).status()
  ).toBe(201);
  const reader = await context.newPage();
  const button = (name: string) => page.getByRole('button', { name, exact: true });
  try {
    expect(
      (
        await request.post(translation, {
          headers,
          data: { locale_code: 'ru', fields: { title: 'До правки' }, status: 'published' },
        })
      ).status()
    ).toBe(201);
    await page.goto(ADMIN_URL + '/content/edit?type=post&slug=' + slug);
    await page.getByRole('link', { name: 'Working draft' }).click();
    // Both editors use #field-title. Wait for the draft and its source before typing.
    await expect(page.getByRole('heading', { name: 'Working draft', exact: true })).toBeVisible();
    await expect(page.locator('#field-title')).toHaveValue(current);
    const endpoint = API_URL + '/api/editorial/post/' + slug;
    await page.route(endpoint, (route) =>
      route.request().method() === 'POST'
        ? route.fulfill({
            status: 503,
            headers: browserResponseHeaders,
            json: { detail: 'Offline for recovery test' },
          })
        : route.continue()
    );
    await page.locator('#field-title').fill(revised);
    await expect(page.getByText('Offline for recovery test')).toBeVisible();
    await page.unroute(endpoint);
    await page.reload();
    await page.getByRole('button', { name: 'Recover local edits' }).click();
    await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toContainText('#1');
    await page.reload();
    await expect(page.locator('#field-title')).toHaveValue(revised);
    await button('Русский').click();
    await page.locator('#translation-title').fill('После правки');
    await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toContainText('#2');
    await reader.goto(url);
    await expect(reader.getByRole('heading', { name: current })).toBeVisible();
    expect((await (await request.get(translation + '/ru')).json()).fields.title).toBe('До правки');
    const results = async () =>
      (
        await (
          await request.get(API_URL + '/api/search', {
            params: { q: revised, content_type: 'post' },
          })
        ).json()
      ).hits.map((hit: { slug: string }) => hit.slug);
    expect(await results()).not.toContain(slug);
    const popup = context.waitForEvent('page');
    await button('Preview').click();
    const preview = await popup;
    await expect(preview.getByRole('heading', { name: 'После правки' })).toBeVisible();
    await preview.close();
    await button('Source').click();
    const reviewer = page.getByRole('combobox', { name: /Reviewer/ });
    await expect(reviewer).toBeVisible();
    await reviewer.selectOption({ index: 1 });
    await expect(reviewer).not.toHaveValue('');
    await expect(button('Send for review')).toBeEnabled();
    await button('Send for review').click();
    await expect(button('Approve')).toBeVisible();
    await expect(page.locator('#field-title')).toBeDisabled();
    await expect(page.locator('#field-body')).toHaveAttribute('contenteditable', 'false');
    await page.screenshot({ path: info.outputPath('editorial.png'), fullPage: true });
    await button('Approve').click();
    await button('Publish').click();
    await expect(button('Undo release as draft')).toBeVisible();
    await expect.poll(results, { timeout: 35000 }).toContain(slug);
    await expect(async () => {
      await reader.reload();
      await expect(reader.getByRole('heading', { name: revised })).toBeVisible({ timeout: 1500 });
    }).toPass({ timeout: 20000 });
    expect((await (await request.get(translation + '/ru')).json()).fields.title).toBe(
      'После правки'
    );
    await button('Undo release as draft').click();
    await expect(page.locator('#field-title')).toHaveValue(current);
    expect((await (await request.get(api + '/' + slug)).json()).fields.title).toBe(revised);
  } finally {
    await request.delete(api + '/' + slug, { headers });
  }
});
