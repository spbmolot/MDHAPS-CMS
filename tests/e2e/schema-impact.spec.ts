import { expect, test } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL } from './env';
import { login } from './helpers';

test('review schema conflicts before editing, importing or deleting a type in use', async ({
  page,
  request,
}, info) => {
  test.setTimeout(140_000);
  const session = await request.post(API_URL + '/api/auth/login', {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  expect(session.ok()).toBeTruthy();
  const headers = { Authorization: 'Bearer ' + (await session.json()).access_token };
  const name = 'handbook_' + Date.now();
  const type = API_URL + '/api/content-types/' + name;
  const list = ADMIN_URL + '/settings/content-types';
  const content = API_URL + '/api/content/' + name;
  const label = 'Handbook ' + Date.now();
  const fields = [
    { name: 'title', label: 'Title', type: 'text', required: true },
    { name: 'edition', label: 'Edition', type: 'text', required: false },
  ];
  expect(
    (
      await request.post(API_URL + '/api/content-types', {
        headers,
        data: { name, label, fields },
      })
    ).status()
  ).toBe(201);
  try {
    expect(
      (
        await request.post(content, {
          headers,
          data: { slug: 'guide', fields: { title: 'Guide' }, status: 'published' },
        })
      ).status()
    ).toBe(201);
    await login(page);
    await page.goto(list + '/' + name);
    const required = page.getByRole('checkbox', { name: 'Required' }).nth(1);
    await required.check();
    const review = page.getByRole('button', { name: 'Review changes' });
    await review.click();
    const dialog = page.getByRole('dialog');
    await expect(dialog.getByRole('link', { name: 'guide' })).toBeVisible();
    await expect(dialog.getByText('edition', { exact: true })).toBeVisible();
    await expect(dialog.getByRole('button', { name: 'Save Changes' })).toHaveCount(0);
    await dialog.screenshot({ path: info.outputPath('schema-conflict.png') });
    await dialog.getByRole('button', { name: 'Cancel' }).click();
    await expect(required).toBeChecked();
    expect((await (await request.get(type, { headers })).json()).fields[1].required).toBe(false);

    await page.goto(list);
    const actions = page.locator(`a[href="/settings/content-types/${name}"]`).locator('..');
    await actions.getByRole('button', { name: 'Delete' }).click();
    await expect(dialog.getByText('Still in use')).toBeVisible();
    await expect(dialog.getByRole('button', { name: 'Delete' })).toHaveCount(0);
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    const filename = 'handbook.json';
    const file = {
      name: filename,
      mimeType: 'application/json',
      buffer: Buffer.from(
        JSON.stringify({ [name]: { label, fields: [fields[0], { ...fields[1], required: true }] } })
      ),
    };
    const input = page.locator('input[type=file]');
    await input.setInputFiles(file);
    await expect(dialog.getByText('Missing required value')).toBeVisible();
    await dialog.getByRole('button', { name: 'Cancel' }).click();

    expect(
      (
        await request.put(content + '/guide', { headers, data: { fields: { edition: 'First' } } })
      ).ok()
    ).toBeTruthy();
    await input.setInputFiles(file);
    await expect(dialog.getByText('Compatible with existing data')).toBeVisible();
    await dialog.getByRole('button', { name: 'Import JSON' }).click();
    await expect(dialog).toBeHidden();
    expect((await (await request.get(type, { headers })).json()).fields[1].required).toBe(true);
    expect((await request.get(content + '/guide')).status()).toBe(200);
  } finally {
    await request.delete(content + '/guide', { headers });
    expect((await request.delete(type, { headers })).status()).toBe(204);
  }
});
