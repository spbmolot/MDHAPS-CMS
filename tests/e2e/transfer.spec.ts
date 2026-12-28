import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('import a draft, edit an isolated copy and transfer only approved fields', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  const slug = 'transfer-' + Date.now();
  const headers = await apiHeaders(request);
  const url = API_URL + '/api/content/post/' + slug;
  const read = async () => (await request.get(url, { headers })).json();
  const testId = (id: string) => page.getByTestId(id);
  await login(page);
  await page.goto(ADMIN_URL + '/transfer');
  await testId('transfer-file-mode').click();
  await expect(testId('transfer-file')).toBeDisabled();
  await testId('transfer-rights').check();
  await testId('transfer-file').setInputFiles({
    name: 'export.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from('type,slug,title,body\npost,' + slug + ',Original title,Initial text'),
  });
  await expect(testId('transfer-plan')).toContainText('Original title');
  await expect(testId('transfer-filter-ready')).toContainText('1');
  await expect(testId('transfer-apply')).toBeEnabled();
  await testId('transfer-row-0').locator('summary').first().click();
  await expect(testId('transfer-preview')).toContainText('Initial text');
  expect((await request.get(url, { headers })).status()).toBe(404);
  await testId('transfer-apply').click();
  await expect(testId('transfer-confirm')).toBeVisible();
  expect((await request.get(url, { headers })).status()).toBe(404);
  await testId('transfer-confirm').click();
  await expect(testId('transfer-complete')).toContainText(slug);
  try {
    const draft = { status: 'draft', version: 1, fields: { title: 'Original title' } };
    expect(await read()).toMatchObject(draft);
    await page.goto(ADMIN_URL + '/sandbox');
    await testId('sandbox-name').fill('Test ' + slug);
    await expect(testId('sandbox-create')).toBeDisabled();
    await testId('sandbox-filter').fill('no-match-' + slug);
    await expect(testId('sandbox-count')).toHaveText(/· 0$/);
    await expect(testId('sandbox-create')).toBeDisabled();
    await testId('sandbox-filter').fill(slug);
    await expect(testId('sandbox-count')).toHaveText(/· 1$/);
    await testId('sandbox-create').click();
    await testId('sandbox-row-post-' + slug).click();
    await page.locator('#field-title').fill('Unsaved title');
    const leaving = page.waitForEvent('dialog', { timeout: 5000 }).then(async (dialog) => {
      await dialog.dismiss();
      return dialog.type();
    });
    await page.locator('#workspace-sidebar a[href$="/transfer"]').click();
    expect(await leaving).toBe('confirm');
    await expect(page.locator('#field-title')).toHaveValue('Unsaved title');
    page.once('dialog', (dialog) => dialog.accept());
    await testId('sandbox-cancel').click();
    await expect(page.locator('#field-title')).toHaveValue('Original title');
    await page.locator('#field-title').fill('Edited title');
    await testId('sandbox-entry').locator('summary').first().click();
    await expect(testId('transfer-preview')).toContainText('Edited title');
    await testId('sandbox-save').click();
    await expect(testId('sandbox-diff')).toContainText('Original title');
    await expect(testId('sandbox-diff')).toContainText('Edited title');
    await expect(testId('sandbox-apply')).toBeDisabled();
    await testId('sandbox-approve').click();
    await testId('sandbox-pick-post-' + slug).check();
    expect(await read()).toMatchObject(draft);

    page.once('dialog', (dialog) => dialog.accept());
    await testId('sandbox-apply').click();
    await expect
      .poll(read)
      .toMatchObject({ status: 'draft', version: 2, fields: { title: 'Edited title' } });
    await expect(testId('sandbox-entry')).toHaveCount(0);
    page.once('dialog', (dialog) => dialog.accept());
    await testId('sandbox-delete').click();
    await expect(testId('sandbox-row-post-' + slug)).toHaveCount(0);
  } finally {
    await request.delete(url, { headers });
  }
});
