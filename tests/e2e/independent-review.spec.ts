import { randomUUID } from 'node:crypto';
import { expect, test } from '@playwright/test';
import schema from '../../examples/page-builder/content-types.json';
import example from '../../examples/page-builder/page.json';
import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

// This scenario imports a page schema and changes a site-wide switch. Use a disposable site.
test.skip(process.env.E2E_EDITORIAL_POLICY !== '1', 'Requires an isolated editorial installation');

test('a second editor approves a page and translation, following a moved discussion', async ({
  page,
  browser,
  request,
}) => {
  test.setTimeout(180000);
  const headers = await apiHeaders(request);
  const api = API_URL + '/api';
  const policy = api + '/editorial/policy';
  const settings = async () => (await request.get(policy, { headers })).json();
  const initial = await settings();
  expect(initial.enabled).toBe(false);
  const slug = 'approval-' + Date.now();
  const revision = api + '/editorial/page/' + slug;
  const workspace = ADMIN_URL + '/content/work?type=page&slug=' + slug;
  const current = async () => (await request.get(revision, { headers })).json();
  const reviewer = await browser.newPage();
  const name = 'reviewer_' + Date.now();
  const credentials = { email: name + '@example.org', password: randomUUID() + 'Z!8a' };
  const roles = await (await request.get(api + '/admin/roles', { headers })).json();
  const role = roles.items.find((r: { name: string }) => r.name === 'editor');
  const users = api + '/admin/users';
  const created = await request.post(users, {
    headers,
    data: { ...credentials, username: name, role_id: role.id },
  });
  expect(created.ok()).toBeTruthy();
  const colleague = (await created.json()).id;
  try {
    await login(page);
    await page.goto(ADMIN_URL + '/settings');
    await page.getByTestId('editorial-policy-toggle').check();
    await page.getByTestId('editorial-policy-save').click();
    await expect.poll(async () => (await settings()).enabled).toBe(true);
    const applied = await request.post(api + '/content-types/import', { headers, data: schema });
    expect(applied.ok(), await applied.text()).toBeTruthy();
    const locale = await request.post(api + '/i18n/locales', {
      headers,
      data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
    });
    expect([201, 409]).toContain(locale.status());
    const seed = await request.post(api + '/content/page', {
      headers,
      data: { ...example, slug, status: 'draft' },
    });
    expect(seed.ok(), await seed.text()).toBeTruthy();
    await page.goto(workspace);
    const title = 'Open house ' + Date.now();
    await page.locator('#field-title').fill(title);
    const saved = async (n: number) => {
      await expect.poll(async () => (await current()).latest?.number).toBe(n);
      await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toContainText('#' + n);
    };
    await saved(1);
    await page.getByTestId('discuss-blocks.0').click();
    await page.getByTestId('discussion-body').fill('Keep the public title short');
    await page.getByTestId('discussion-add').click();
    await expect(page.getByTestId('discussion-go-blocks.0')).toBeVisible();
    await page.getByTestId('move-down-blocks.0').click();
    await saved(2);
    await expect(page.getByTestId('discussion-go-blocks.1')).toBeVisible();
    await page.getByTestId('discussion-go-blocks.1').click();
    await expect(page.locator('[data-item-path="blocks.1"]')).toBeInViewport();
    await page.getByRole('button', { name: 'Русский', exact: true }).click();
    await page.locator('#translation-title').fill('Открытая мастерская');
    await saved(3);
    await page.getByRole('button', { name: 'Source', exact: true }).click();
    await page.getByRole('button', { name: 'Send for review', exact: true }).click();
    await expect(page.getByTestId('editorial-approve')).toBeDisabled();
    const before = await current();
    expect(before.latest.state).toBe('review');
    const refused = await request.post(revision, {
      headers,
      data: {
        action: 'approve',
        base_version: before.base_version,
        expected_id: before.latest.id,
        expected_lock: before.latest.lock,
      },
    });
    expect(refused.status()).toBe(403);
    await reviewer.goto(ADMIN_URL + '/login');
    await reviewer.locator('#email').fill(credentials.email);
    await reviewer.locator('#password').fill(credentials.password);
    await reviewer.locator('button[type="submit"]').click();
    await expect(reviewer).toHaveURL(/\/dashboard$/);
    await reviewer.goto(workspace);
    await reviewer.getByTestId('editorial-approve').click();
    await expect.poll(async () => (await current()).latest.state).toBe('approved');
    await reviewer.getByTestId('editorial-publish').click();
    await expect.poll(async () => (await current()).latest.state).toBe('published');
    const published = await request.get(api + '/content/page/' + slug);
    expect(published.ok()).toBeTruthy();
    expect((await published.json()).fields.title).toBe(title);
    const translation = await request.get(api + '/i18n/content/page/' + slug + '/translations/ru');
    expect((await translation.json()).fields.title).toBe('Открытая мастерская');
    // A live correction starts a new review cycle. Both public versions must stay
    // on the approved text until the replacement has its own independent approval.
    await page.goto(workspace);
    const correction = title + ' at 2 pm';
    await page.locator('#field-title').fill(correction);
    await saved(4);
    await page.getByRole('button', { name: 'Русский', exact: true }).click();
    const russian = 'Открытая мастерская в 14:00';
    await page.locator('#translation-title').fill(russian);
    await saved(5);
    await page.getByRole('button', { name: 'Source', exact: true }).click();
    await page.getByRole('button', { name: 'Send for review', exact: true }).click();
    await expect(page.getByTestId('editorial-approve')).toBeDisabled();
    const liveTitle = async () =>
      (await (await request.get(api + '/content/page/' + slug)).json()).fields.title;
    const translatedTitle = async () =>
      (await (await request.get(api + '/i18n/content/page/' + slug + '/translations/ru')).json())
        .fields.title;
    expect(await liveTitle()).toBe(title);
    expect(await translatedTitle()).toBe('Открытая мастерская');
    await reviewer.goto(workspace);
    await reviewer.getByTestId('editorial-approve').click();
    await reviewer.getByTestId('editorial-publish').click();
    await expect.poll(liveTitle).toBe(correction);
    await expect.poll(translatedTitle).toBe(russian);
  } finally {
    await reviewer.close();
    const state = await settings();
    if (state.enabled) {
      expect(
        (
          await request.put(policy, { headers, data: { enabled: false, version: state.version } })
        ).ok()
      ).toBeTruthy();
    }
    await request.delete(api + '/content/page/' + slug, { headers });
    await request.delete(users + '/' + colleague, { headers });
  }
});
