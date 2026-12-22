import { expect, test } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL, SITE_URL } from './env';
import { login } from './helpers';

test('reuse a section, then warn about a draft block missing from the active theme', async ({
  page,
  request,
}) => {
  test.setTimeout(100_000);
  const auth = await request.post(`${API_URL}/api/auth/login`, {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  const headers = { Authorization: 'Bearer ' + (await auth.json()).access_token };
  const schema = API_URL + '/api/content-types/page';
  const original = (await (await request.get(schema, { headers })).json()).fields.filter(
    (field: { source?: string }) => !field.source
  );
  const fields = [
    ...original,
    {
      name: 'blocks',
      label: 'Blocks',
      type: 'blocks',
      block_types: ['hero', 'unsupported'].map((name) => ({
        name,
        label: name,
        children: [{ name: 'title', type: 'text', label: 'Title', required: true }],
      })),
    },
  ];
  const slug = 'draft-' + Date.now();
  const content = API_URL + '/api/content/page';
  const url = content + '/' + slug;
  const sectionName = 'Cover ' + slug;
  const library = page.getByTestId('sections');
  expect((await request.put(schema, { headers, data: { fields } })).ok()).toBeTruthy();
  try {
    await login(page);
    await page.goto(ADMIN_URL + '/content/new?type=page');
    await page.getByTestId('add-block-blocks-hero').click();
    const title = (n: number) => page.locator(`[id="field-blocks.${n}.title"]`);
    await title(0).fill('First');
    await library.locator('summary').click();
    await library.getByLabel('Section name').fill(sectionName);
    await library.getByRole('button', { name: 'Save', exact: true }).click();
    await library.getByRole('button', { name: 'Insert a copy' }).click();
    await expect(title(1)).toHaveValue('First');
    await title(1).fill('Second');
    await expect(title(0)).toHaveValue('First');
    page.once('dialog', (dialog) => dialog.accept());
    await library.getByRole('button', { name: 'Delete' }).click();
    await expect(library.getByRole('button', { name: 'Delete' })).toBeHidden();
    await expect(title(1)).toHaveValue('Second');
    await page.getByTestId('add-block-blocks-unsupported').click();
    await expect(page.getByRole('alert').filter({ hasText: 'unsupported' })).toBeVisible();
    expect(
      (
        await request.post(content, {
          headers,
          data: {
            slug,
            fields: {
              title: 'Draft',
              body: '<p>Draft body</p>',
              blocks: [{ type: 'unsupported', title: 'Extra' }],
            },
          },
        })
      ).status()
    ).toBe(201);
    const token = (await (await request.post(url + '/preview-token', { headers })).json())
      .preview_token;
    await page.goto(`${SITE_URL}/${slug}?preview_token=${token}`);
    await expect(
      page.getByRole('alert').filter({ hasText: 'cannot display this block' })
    ).toBeVisible();
    expect((await request.post(url + '/publish', { headers })).status()).toBe(409);
    expect((await request.get(url)).status()).toBe(404);
  } finally {
    const sections = await (await request.get(API_URL + '/api/sections', { headers })).json();
    for (const row of sections)
      if (row.name === sectionName)
        await request.delete(API_URL + '/api/sections/' + row.id, { headers });
    await request.delete(url, { headers });
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});
