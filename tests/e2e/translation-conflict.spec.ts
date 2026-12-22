import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('two translation editors can compare and merge their changes without a stale delete', async ({
  page,
  context,
  request,
}, testInfo) => {
  test.setTimeout(180_000);
  await login(page);
  const headers = await apiHeaders(request);
  const locale = await request.post(`${API_URL}/api/i18n/locales`, {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());
  const slug = `translation-test-${Date.now()}`;
  const post = `${API_URL}/api/content/post`;
  const translations = `${API_URL}/api/i18n/content/post/${slug}/translations`;
  const created = await request.post(post, {
    headers,
    data: {
      slug,
      status: 'published',
      fields: { title: 'The print studio', body: '<p>Open daily</p>' },
    },
  });
  expect(created.status()).toBe(201);

  try {
    const seed = await request.post(translations, {
      headers,
      data: {
        locale_code: 'ru',
        status: 'draft',
        fields: { title: 'Студия', excerpt: 'На этой неделе', body: '<p>Открыто ежедневно</p>' },
      },
    });
    expect(seed.status()).toBe(201);
    const other = await context.newPage();
    for (const tab of [page, other]) {
      await tab.goto(`${ADMIN_URL}/content/edit?type=post&slug=${slug}`);
      await tab.getByRole('button', { name: /Translations/ }).click();
      await tab.getByTestId('translation-ru').getByRole('button', { name: 'Edit' }).click();
      await expect(tab.locator('#translation-title')).toHaveValue('Студия');
    }
    await page.locator('#translation-title').fill('Типография');
    await page.getByTestId('translation-status').selectOption('published');
    await page.getByRole('button', { name: 'Save translation' }).click();
    await expect(page.getByTestId('translation-ru')).toContainText('Published');

    const save = other.getByRole('button', { name: 'Save translation' });
    await other.locator('#translation-title').fill('Печатная мастерская');
    await other.locator('#translation-excerpt').fill('Сегодня открыто до семи');
    const rejected = other.waitForResponse(
      (res) => res.request().method() === 'PUT' && res.url() === translations + '/ru'
    );
    await save.click();
    expect((await rejected).status()).toBe(409);
    const conflict = other.getByTestId('translation-conflict');
    await expect(conflict).toContainText('version 2');
    await expect(other.locator('#translation-title')).toHaveValue('Печатная мастерская');
    await expect(save).toBeDisabled();
    // The other editor changed the publication status. Our own excerpt also survives.
    await expect(conflict.getByTestId('resolve-status').locator('[value=saved]')).toBeChecked();
    await expect(
      conflict.getByTestId('resolve-fields.excerpt').locator('[value=draft]')
    ).toBeChecked();
    const resolve = conflict.getByRole('button', { name: 'Apply to editor' });
    await expect(resolve).toBeDisabled();
    const title = conflict.getByTestId('resolve-fields.title');
    await expect(title).toContainText('Типография');
    await title.locator('[value=saved]').check();
    await conflict.screenshot({ path: testInfo.outputPath('translation-conflict.png') });
    await resolve.click();
    await expect(conflict).toBeHidden();
    await expect(other.locator('#translation-title')).toHaveValue('Типография');
    await expect(other.locator('#translation-excerpt')).toHaveValue('Сегодня открыто до семи');
    await expect(other.getByTestId('translation-status')).toHaveValue('published');
    // Resolving choices only refills the form; it does not save or publish automatically.
    expect(await (await request.get(translations + '/ru')).json()).toMatchObject({
      version: 2,
      fields: { excerpt: 'На этой неделе' },
    });
    await save.click();
    await expect(other.getByTestId('translation-editor')).toBeHidden();

    page.once('dialog', (dialog) => dialog.accept());
    await page.getByTestId('translation-ru').getByRole('button', { name: 'Delete' }).click();
    await expect(page.getByRole('alert').filter({ hasText: 'Nothing was deleted' })).toBeVisible();
    expect(await (await request.get(translations + '/ru')).json()).toMatchObject({
      version: 3,
      status: 'published',
      fields: { title: 'Типография', excerpt: 'Сегодня открыто до семи' },
    });
  } finally {
    expect((await request.delete(post + '/' + slug, { headers })).ok()).toBeTruthy();
  }
});
