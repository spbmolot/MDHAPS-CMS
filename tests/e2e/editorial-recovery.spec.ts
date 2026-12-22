import { expect, test as base } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, browserResponseHeaders, login } from './helpers';

const users = API_URL + '/api/admin/users';
const first = 'Первая версия';
const local = 'Локальная правка';
const remote = 'Правка коллеги';

type Article = {
  headers: { Authorization: string };
  workspace: string;
  translation: string;
  create: (title: string) => Promise<{ id: string; version: number }>;
  offline: () => Promise<void>;
};

const test = base.extend<{ article: Article }>({
  article: async ({ page, request }, use) => {
    await login(page);
    const headers = await apiHeaders(request);
    const slug = 'recover-' + Date.now();
    const posts = API_URL + '/api/content/post';
    const workspace = API_URL + '/api/editorial/post/' + slug;
    const translations = API_URL + '/api/i18n/content/post/' + slug + '/translations';
    const locale = await request.post(API_URL + '/api/i18n/locales', {
      headers,
      data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
    });
    expect([201, 409]).toContain(locale.status());
    const created = await request.post(posts, {
      headers,
      data: { slug, status: 'published', fields: { title: 'Original', body: 'Text' } },
    });
    expect(created.status()).toBe(201);
    try {
      await use({
        headers,
        workspace,
        translation: translations + '/ru',
        async create(title) {
          const result = await request.post(translations, {
            headers,
            data: { locale_code: 'ru', fields: { title }, status: 'published' },
          });
          expect(result.status()).toBe(201);
          return result.json();
        },
        async offline() {
          await page.goto(ADMIN_URL + '/content/work?type=post&slug=' + slug);
          await page.getByRole('button', { name: 'Русский', exact: true }).click();
          await page.route(workspace, (route) =>
            route.request().method() === 'POST'
              ? route.fulfill({
                  status: 503,
                  headers: browserResponseHeaders,
                  json: { detail: 'Translation save offline' },
                })
              : route.continue()
          );
          await page.locator('#translation-title').fill(local);
          await expect(page.getByText('Translation save offline')).toBeVisible();
          await page.unroute(workspace);
        },
      });
    } finally {
      await request.delete(posts + '/' + slug, { headers });
    }
  },
});

test('a second editor updates the live translation while the first autosave is offline', async ({
  article,
  request,
  page,
}) => {
  const { headers, workspace, translation } = article;
  const roles = await (await request.get(API_URL + '/api/admin/roles', { headers })).json();
  const role = roles.items.find((r: { name: string }) => r.name === 'editor');
  const username = 'colleague_' + Date.now();
  const credentials = { email: username + '@example.org', password: username + 'Aa!1' };
  const user = await request.post(users, {
    headers,
    data: { ...credentials, username, role_id: role.id },
  });
  expect(user.ok()).toBeTruthy();
  const userId = (await user.json()).id;
  try {
    const signedIn = await request.post(API_URL + '/api/auth/login', { data: credentials });
    expect(signedIn.ok()).toBeTruthy();
    const editor = { Authorization: 'Bearer ' + (await signedIn.json()).access_token };
    const original = await article.create(first);
    await article.offline();
    const update = async (version: number, title: string) => {
      const result = await request.put(translation, {
        headers: editor,
        data: {
          expected_id: original.id,
          expected_version: version,
          fields: { title, excerpt: 'Новое описание' },
        },
      });
      expect(result.status()).toBe(200);
    };
    await update(1, remote);
    await page.reload();
    const panel = page.getByTestId('editorial-recovery');
    const apply = panel.getByRole('button', { name: 'Apply to editor' });
    const confirm = page.getByRole('button', { name: 'Confirm translation' });
    await expect(panel).toContainText('version 2');
    for (const text of [first, local, remote]) await expect(panel).toContainText(text);
    await expect(panel.getByText('Recover local edits')).toHaveCount(0);
    await expect(apply).toBeDisabled();
    await expect(page.locator('#field-title')).toBeDisabled();
    await page.reload();
    await expect(panel).toContainText(local);
    await panel.locator('[name="fields.title"][value="draft"]').check();
    await expect(apply).toBeDisabled();
    await panel.locator('[name="fields.excerpt"][value="saved"]').check();
    await page.clock.install();
    await apply.click();
    await expect(page.locator('#translation-title')).toHaveValue(local);
    await expect(page.getByText(/Autosave is paused/)).toBeVisible();
    await page.clock.fastForward(2500);
    const state = async () => (await request.get(workspace, { headers })).json();
    expect((await state()).latest).toBeNull();
    // A third version appeared between the comparison and confirmation.
    await update(2, 'Третья версия');
    await confirm.click();
    await expect(panel).toContainText('version 3');
    await expect(panel).toContainText('Третья версия');
    await expect(panel).toContainText(local);
    await panel.locator('[name="fields.title"][value="saved"]').check();
    await apply.click();
    await confirm.click();
    await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toContainText('#1');
    expect((await state()).revision.translations.ru).toMatchObject({
      id: original.id,
      version: 3,
      fields: { title: 'Третья версия', excerpt: 'Новое описание' },
    });
    await page.reload();
    await expect(page.locator('#field-title')).toBeEnabled();
    await expect(panel).toHaveCount(0);
    for (const name of ['Send for review', 'Approve', 'Publish']) {
      await page.getByRole('button', { name, exact: true }).click();
    }
    await expect(page.getByRole('button', { name: 'Undo release as draft' })).toBeVisible();
    expect(await (await request.get(translation)).json()).toMatchObject({
      version: 4,
      fields: { title: 'Третья версия', excerpt: 'Новое описание' },
    });
  } finally {
    await request.delete(users + '/' + userId, { headers });
  }
});

for (const action of ['created', 'deleted', 'recreated'] as const) {
  test(
    'offline translation recovery after the translation was ' + action,
    async ({ article, page, request }) => {
      const { headers, workspace, translation } = article;
      const original = action === 'created' ? null : await article.create(first);
      await article.offline();
      if (original) expect((await request.delete(translation, { headers })).status()).toBe(204);
      // Recreate the same text and version so only the translation id distinguishes it.
      const live = action === 'deleted' ? null : await article.create(first);
      if (action === 'recreated') {
        expect(live?.version).toBe(original?.version);
        expect(live?.id).not.toBe(original?.id);
      }
      await page.reload();
      const panel = page.getByTestId('editorial-recovery');
      await expect(panel).toContainText(local);
      await expect(panel.getByText('Recover local edits')).toHaveCount(0);
      if (action === 'deleted') {
        await expect(panel).toContainText('The translation was deleted');
        await panel.getByRole('button', { name: 'Continue as a new draft' }).click();
      } else {
        const apply = panel.getByRole('button', { name: 'Apply to editor' });
        await expect(apply).toBeDisabled();
        for (const radio of await panel.locator('input[value="draft"]').all()) await radio.check();
        await apply.click();
      }
      await expect(page.locator('#translation-title')).toHaveValue(local);
      await page.getByRole('button', { name: 'Confirm translation' }).click();
      await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toContainText('#1');
      const state = await (await request.get(workspace, { headers })).json();
      expect(state.revision.translations.ru).toMatchObject({
        id: live?.id ?? null,
        version: live?.version ?? null,
        fields: { title: local },
      });
      expect((await request.get(translation)).status()).toBe(live ? 200 : 404);
    }
  );
}

test('changing just the revision lock forces comparison and discarding requires confirmation', async ({
  article,
  page,
  request,
}) => {
  const { headers, workspace } = article;
  await article.create(first);
  const saved = await request.post(workspace, {
    headers,
    data: {
      action: 'save',
      base_version: 1,
      expected_id: null,
      expected_lock: null,
      fields: { title: 'Original', body: 'Text' },
    },
  });
  expect(saved.ok()).toBeTruthy();
  const before = await saved.json();
  await article.offline();
  const state = await (await request.get(workspace, { headers })).json();
  const assigned = await request.post(workspace, {
    headers,
    data: {
      action: 'assign',
      base_version: 1,
      expected_id: before.id,
      expected_lock: before.lock,
      assignee: state.people[0].id,
    },
  });
  expect(assigned.ok()).toBeTruthy();
  expect((await assigned.json()).lock).not.toEqual(before.lock);
  await page.reload();
  const panel = page.getByTestId('editorial-recovery');
  await expect(panel.getByRole('button', { name: 'Apply to editor' })).toBeDisabled();
  const discard = panel.getByRole('button', { name: 'Discard local edits' });
  page.once('dialog', (d) => d.dismiss());
  await discard.click();
  await page.reload();
  await expect(panel).toContainText(local);
  page.once('dialog', (d) => d.accept());
  await discard.click();
  await expect(panel).toHaveCount(0);
  await expect(page.locator('#field-title')).toBeEnabled();
});
