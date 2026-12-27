import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('typography previews the current field, survives disable and retries without saving', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const plugin = API_URL + '/api/plugins/typographer';
  const posts = API_URL + '/api/content/post';
  const slug = 'typography-' + Date.now();
  const toggle = async (action: 'enable' | 'disable') => {
    expect((await request.post(plugin + '/' + action, { headers })).ok()).toBeTruthy();
  };
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-typographer');
  await expect(card).toBeVisible();
  const enable = card.getByRole('button', { name: 'Enable' });
  const initiallyDisabled = await enable.isVisible();
  const created = await request.post(posts, {
    headers,
    data: {
      slug,
      status: 'draft',
      fields: { title: 'Title', body: '<p>Body</p>', excerpt: 'Original' },
    },
  });
  expect(created.status()).toBe(201);
  try {
    if (initiallyDisabled) await enable.click();
    await expect(card.getByRole('button', { name: 'Disable' })).toBeVisible();
    await page.goto(ADMIN_URL + '/content/edit?type=post&slug=' + slug);
    const field = page.locator('#field-excerpt');
    const keep = '`"code" - a` ["link" - b](/a-b)';
    const source = '"Текст" - ' + keep;
    await field.fill(source);
    await page.locator('#typographer-preview-field').selectOption('excerpt');
    const button = page.getByTestId('typographer-preview-request');
    const preview = page.locator('#typographer-preview-preview');
    await button.click();
    await expect(preview).toHaveValue('«Текст» — ' + keep);
    await expect(preview).not.toBeEditable();
    await expect(field).toHaveValue(source);

    await field.fill('"Новый" -- текст');
    await expect(page.getByTestId('typographer-preview-stale')).toBeVisible();
    await toggle('disable');
    await button.click();
    await expect(page.getByRole('group', { name: 'Typography' }).getByRole('alert')).toBeVisible();
    await expect(preview).toHaveCount(0);
    await toggle('enable');
    await button.click();
    await expect(preview).toHaveValue('«Новый» — текст');
    await expect(field).toHaveValue('"Новый" -- текст');
    const saved = await request.get(posts + '/' + slug, { headers });
    expect((await saved.json()).fields.excerpt).toBe('Original');
    await toggle('disable');
    await page.reload();
    await expect(field).toBeVisible();
    await expect(button).toHaveCount(0);
  } finally {
    await toggle(initiallyDisabled ? 'disable' : 'enable');
    await request.delete(posts + '/' + slug, { headers });
  }
});
