import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('UTM builder copies a link, recovers from errors and disappears when disabled', async ({
  page,
  request,
  context,
}) => {
  const headers = await apiHeaders(request);
  const plugin = API_URL + '/api/plugins/utm-builder';
  const toggle = async (action: 'enable' | 'disable') => {
    expect((await request.post(plugin + '/' + action, { headers })).ok()).toBeTruthy();
  };
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: ADMIN_URL });
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-utm-builder');
  await expect(card).toBeVisible();
  const initiallyDisabled = await card.getByRole('button', { name: 'Enable' }).isVisible();
  const posts = API_URL + '/api/content/post';
  const slug = 'utm-' + Date.now();
  const created = await request.post(posts, {
    headers,
    data: {
      slug,
      status: 'draft',
      fields: { title: 'UTM', body: '<p>Body</p>', excerpt: 'Original' },
    },
  });
  expect(created.status()).toBe(201);
  try {
    if (initiallyDisabled) await toggle('enable');
    await page.goto(ADMIN_URL + '/content/edit?type=post&slug=' + slug);
    const panel = page.locator('details').filter({ hasText: 'UTM Builder' });
    await panel.locator('summary').click();
    const url = panel.getByLabel('URL', { exact: true });
    const source = panel.getByLabel('utm_source');
    const preview = panel.getByRole('button', { name: 'Preview' });
    const output = panel.getByLabel('UTM URL');
    const copy = panel.getByRole('button', { name: 'Copy URL' });
    await url.fill('https://example.org/?a=1&a=2&utm_source=old#section');
    await source.fill('A&B');
    await preview.click();
    const expected = 'https://example.org/?a=1&a=2&utm_source=A%26B#section';
    await expect(output).toHaveValue(expected);
    await copy.click();
    await expect(panel.getByRole('status')).toHaveText('Copied');
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(expected);

    await url.fill('not a URL');
    await expect(copy).toHaveCount(0);
    await preview.click();
    await expect(panel.getByRole('alert')).toBeVisible();
    await url.fill('https://example.org/#retry');
    await preview.click();
    await copy.click();
    await expect(panel.getByRole('status')).toHaveText('Copied');
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(
      'https://example.org/?utm_source=A%26B#retry'
    );
    await expect(page.locator('#field-excerpt')).toHaveValue('Original');
    await toggle('disable');
    await page.reload();
    await expect(page.locator('#field-excerpt')).toBeVisible();
    await expect(page.getByText('UTM Builder')).toHaveCount(0);
  } finally {
    await request.delete(posts + '/' + slug, { headers });
    await toggle(initiallyDisabled ? 'disable' : 'enable');
  }
});
