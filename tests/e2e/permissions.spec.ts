import { expect, test } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('a delegated writer can create a draft, cannot publish it and loses editing access after a role change', async ({
  page,
  request,
  browser,
}) => {
  test.setTimeout(160_000);
  const id = Date.now();
  const name = `writer_${id}`;
  const slug = `delegated-${id}`;
  const email = `${name}@example.org`;
  const password = `Temporary-${id}!`;
  const admin = await request.post(`${API_URL}/api/auth/login`, {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  expect(admin.ok()).toBeTruthy();
  const headers = { Authorization: 'Bearer ' + (await admin.json()).access_token };
  const content = `${API_URL}/api/content/page/${slug}`;
  const users = `${API_URL}/api/admin/users`;
  const roles = `${API_URL}/api/admin/roles`;
  const author = await browser.newPage();
  let userId = '';
  let roleId = '';
  try {
    await login(page);
    await page.goto(`${ADMIN_URL}/users`);
    await page.getByRole('button', { name: 'Roles & Permissions' }).click();
    await page.getByRole('button', { name: 'Create Custom Role' }).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByLabel('Role name').fill(name);
    await dialog.locator('[value="content:write:own"]').check();
    await expect(dialog.locator('[value="content:read"]')).toBeChecked();
    await expect(dialog.locator('[value="content:publish"]')).not.toBeChecked();
    const saving = page.waitForResponse(
      (r) => r.url() === roles && r.request().method() === 'POST'
    );
    await dialog.getByRole('button', { name: 'Create', exact: true }).click();
    const response = await saving;
    expect(response.ok()).toBeTruthy();
    roleId = (await response.json()).id;
    const card = page.getByTestId('role-' + name);
    await expect(card).toBeVisible();
    const registered = await request.post(users, {
      headers,
      data: { email, username: name, password, role_id: roleId },
    });
    expect(registered.ok()).toBeTruthy();
    userId = (await registered.json()).id;

    await author.goto(ADMIN_URL + '/login');
    await author.locator('#email').fill(email);
    await author.locator('#password').fill(password);
    await author.locator('button[type="submit"]').click();
    const writerHeaders = await apiHeaders(request, email, password);
    await expect(author).toHaveURL(/\/dashboard$/);
    await expect(
      author.getByRole('navigation').getByRole('link', { name: 'Content', exact: true })
    ).toBeVisible();
    await expect(
      author.getByRole('navigation').getByRole('link', { name: 'Users & Roles' })
    ).toHaveCount(0);
    await author.goto(ADMIN_URL + '/users');
    await expect(author.getByTestId('access-denied')).toBeVisible();
    expect((await request.get(users, { headers: writerHeaders })).status()).toBe(403);

    await author.goto(ADMIN_URL + '/content/new?type=page');
    await author.locator('#field-title').fill(slug);
    await author.locator('.ProseMirror').first().fill('Private draft');
    await expect(author.locator('#status')).toHaveCount(0);
    await author.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(author).toHaveURL(/\/content\?type=page$/);
    const record = await request.get(content, { headers });
    expect((await record.json()).status).toBe('draft');
    expect((await request.post(content + '/publish', { headers: writerHeaders })).status()).toBe(
      403
    );
    const editUrl = ADMIN_URL + '/content/edit?type=page&slug=' + slug;
    await author.goto(editUrl);
    await expect(author.getByRole('button', { name: 'Save Changes' })).toBeVisible();
    await card.getByRole('button', { name: 'Edit role' }).click();
    await dialog.locator('[value="content:write:own"]').uncheck();
    await dialog.locator('[value="content:read"]').check();
    await dialog.locator('[value="operations:read"]').check();
    await dialog.getByRole('button', { name: 'Save Changes' }).click();
    await expect(dialog).toBeHidden();
    await author.reload();
    await expect(author.getByText('Read only', { exact: true })).toBeVisible();
    await expect(author.getByRole('button', { name: 'Save Changes' })).toHaveCount(0);
    const denied = await request.put(content, {
      headers: writerHeaders,
      data: { fields: { title: 'denied' } },
    });
    expect(denied.status()).toBe(403);
    expect((await (await request.get(content, { headers })).json()).fields.title).toBe(slug);

    await author.goto(ADMIN_URL + '/settings');
    await expect(author.getByTestId('jobs-search')).toBeVisible();
    await expect(author.getByTestId('retry-jobs')).toHaveCount(0);
    await expect(author.getByTestId('reindex')).toHaveCount(0);

    const statsOnly = await request.patch(roles + '/' + roleId, {
      headers,
      data: { permissions: ['dashboard:read'] },
    });
    expect(statsOnly.ok()).toBeTruthy();
    const summary = author.waitForResponse((r) => r.url() === API_URL + '/api/admin/stats');
    await author.goto(ADMIN_URL + '/dashboard');
    const totals = await (await summary).json();
    for (const key of ['content', 'media', 'users']) {
      await expect(author.getByTestId(`dashboard-${key}-total`)).toHaveText(
        String(totals[key].total)
      );
      await expect(author.locator(`a[href="/${key}"]`)).toHaveCount(0);
    }
    await expect(author.getByText('Recent changes', { exact: true })).toHaveCount(0);

    expect((await request.delete(content, { headers })).ok()).toBeTruthy();
    expect((await request.delete(users + '/' + userId, { headers })).ok()).toBeTruthy();
    userId = '';
    page.once('dialog', (modal) => modal.accept());
    await card.getByRole('button', { name: 'Delete role' }).click();
    await expect(card).toBeHidden();
    roleId = '';
  } finally {
    await author.close();
    if (userId) {
      await request.delete(content, { headers });
      await request.delete(users + '/' + userId, { headers });
    }
    if (roleId) await request.delete(roles + '/' + roleId, { headers });
  }
});

test('the API key editor preserves legacy scopes and offers granular permissions', async ({
  page,
  request,
}) => {
  test.setTimeout(100_000);
  const session = await request.post(API_URL + '/api/auth/login', {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  const headers = { Authorization: 'Bearer ' + (await session.json()).access_token };
  const name = 'Scopes ' + Date.now();
  const endpoint = API_URL + '/api/api-keys';
  const key = await request.post(endpoint, { headers, data: { name, scopes: ['read:media'] } });
  expect(key.ok()).toBeTruthy();
  const { id } = await key.json();
  try {
    await login(page);
    await page.goto(ADMIN_URL + '/settings/api-keys');
    const card = page.getByTestId('key-' + id);
    await card.getByRole('button', { name: 'Edit', exact: true }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog.locator('[value="read:media"]')).toBeChecked();
    await dialog.locator('[value="content:write"]').check();
    await expect(dialog.locator('[value="operations:read"]')).not.toBeChecked();
    await expect(dialog.locator('[value="content:publish"]')).not.toBeChecked();
    const update = page.waitForResponse(
      (r) => r.url() === endpoint + '/' + id && r.request().method() === 'PATCH'
    );
    await dialog.getByRole('button', { name: 'Save Changes' }).click();
    const result = await update;
    expect(result.ok()).toBeTruthy();
    expect((await result.json()).scopes.sort()).toEqual(['content:write', 'read:media']);
  } finally {
    await request.delete(endpoint + '/' + id, { headers });
  }
});
