import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('a new translation inherits the source and retained numbers need individual consent', async ({
  page,
  request,
}) => {
  test.setTimeout(150_000);
  await login(page);
  const headers = await apiHeaders(request);
  const api = API_URL + '/api';
  const slug = 'number-review-' + Date.now();
  const post = api + '/content/post';
  const path = api + '/editorial/post/' + slug;
  const button = (name: string) => page.getByRole('button', { name, exact: true });
  for (const [code, name, native_name] of [
    ['ru', 'Russian', 'Русский'],
    ['fr', 'French', 'Français'],
  ]) {
    const response = await request.post(api + '/i18n/locales', {
      headers,
      data: { code, name, native_name },
    });
    expect([201, 409]).toContain(response.status());
  }
  const initial = await request.post(post, {
    headers,
    data: { slug, status: 'published', fields: { title: '12 weeks', body: 'Text' } },
  });
  expect(initial.status()).toBe(201);
  try {
    const draft = await request.post(path, {
      headers,
      data: {
        action: 'save',
        base_version: 1,
        expected_id: null,
        expected_lock: null,
        fields: { title: '16 weeks', body: 'Text' },
      },
    });
    expect(draft.ok()).toBeTruthy();
    const { languages } = await (await request.get(path, { headers })).json();
    const title = page.locator('#translation-title');
    const saved = page.getByRole('status').filter({ hasText: 'Saved' });

    // Make the schema arrive first. A failed schema must not open a new
    // translation using the generic fields, even when the workspace is ready.
    const url = ADMIN_URL + '/content/work?type=post&slug=' + slug + '&translation=ru';
    await page.route(api + '/content-types/post', (route) => route.fulfill({ status: 503 }), {
      times: 1,
    });
    await page.goto(url);
    await expect(page.getByRole('alert').filter({ hasText: 'Refresh' })).toBeVisible();
    await expect(title).toHaveCount(0);
    await page.route(
      path,
      async (route) => {
        const response = await route.fetch();
        await new Promise((resolve) => setTimeout(resolve, 350));
        await route.fulfill({ response });
      },
      { times: 1 }
    );
    await page.getByRole('button', { name: 'Refresh', exact: true }).last().click();
    await expect(title).toHaveValue('16 weeks');

    // Reverse the order. The inherited values must still be present.
    await page.route(api + '/content-types/post', async (route) => {
      const response = await route.fetch();
      await new Promise((resolve) => setTimeout(resolve, 250));
      await route.fulfill({ response });
    });
    await page.reload();
    await expect(title).toHaveValue('16 weeks');
    await title.fill('12 недель');
    await expect(saved).toContainText('#2');
    await button(languages.fr.name).click();
    await title.fill('１２ semaines');
    await expect(saved).toContainText('#3');
    await button('Send for review').click();
    const dialog = page.getByRole('dialog', { name: 'Check numbers in translations' });
    const submit = dialog.getByRole('button', { name: 'Send for review' });
    const ru = dialog.getByRole('checkbox', { name: /ru.*title/ });
    const fr = dialog.getByRole('checkbox', { name: /fr.*title/ });
    await expect(dialog.getByRole('checkbox')).toHaveCount(2);
    await expect(dialog).toContainText('１２ semaines');
    await ru.check();
    await expect(submit).toBeDisabled();
    await fr.check();
    await expect(submit).toBeEnabled();
    await dialog.getByRole('button', { name: /Edit.*ru/ }).click();
    await expect(title).toHaveValue('12 недель');
    await title.fill('16 недель');
    await expect(saved).toContainText('#4');
    await button('Send for review').click();
    await expect(dialog.getByRole('checkbox')).toHaveCount(1);
    await expect(fr).not.toBeChecked();
    await expect(submit).toBeDisabled();
    await fr.check();
    await submit.click();
    await button('Resume editing').click();
    await button('Send for review').click();
    await expect(fr).not.toBeChecked();
    await fr.check();
    await submit.click();
    await button('Approve').click();
    await expect(button('Publish')).toBeEnabled();
  } finally {
    await request.delete(post + '/' + slug, { headers });
  }
});
