import { expect, test } from '@playwright/test';

import { test as appearanceTest } from './appearance';
import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL, SITE_URL } from './env';
import { login } from './helpers';

appearanceTest(
  'changing the interface language keeps the draft, changing its type starts a new one',
  async ({ page, preferences }) => {
    await login(page);
    await page.goto(`${ADMIN_URL}/content/new?type=post`);
    await page.locator('#field-title').fill('My draft');
    await page.locator('#field-excerpt').fill('Unsaved excerpt');
    await page.locator('.ProseMirror').click();
    await page.keyboard.type('Unsaved body');
    await page.locator('#status').selectOption('published');

    await page.getByRole('button', { name: 'Language' }).click();
    // Check the draft after the schema reload that previously cleared it.
    const reload = page.waitForResponse(
      (res) => res.request().method() === 'GET' && res.url().endsWith('/api/content-types/post')
    );
    await page.getByRole('option', { name: 'Русский' }).click();
    await (await reload).finished();
    await expect.poll(preferences).toMatchObject({ locale: 'ru' });
    await expect(page.locator('html')).toHaveAttribute('lang', 'ru');
    await expect(page.locator('#field-title')).toHaveValue('My draft');
    await expect(page.locator('#field-excerpt')).toHaveValue('Unsaved excerpt');
    await expect(page.locator('.ProseMirror')).toHaveText('Unsaved body');
    await expect(page.locator('#slug')).toHaveValue('my-draft');
    await expect(page.locator('#status')).toHaveValue('published');

    await page.locator('#content-type').selectOption('page');
    await expect(page.locator('#field-meta_description')).toBeVisible();
    await expect(page.locator('#field-title')).toHaveValue('');
    await expect(page.locator('#slug')).toHaveValue('');
    await expect(page.locator('#status')).toHaveValue('draft');
  }
);

test('a stale editor keeps its input and cannot overwrite the published article or SEO', async ({
  page,
  context,
  request,
}) => {
  const stamp = Date.now();
  const title = `Editor post ${stamp}`;
  const slug = `editor-post-${stamp}`;
  const editUrl = `${ADMIN_URL}/content/edit?type=post&slug=${slug}`;
  await login(page);
  await page.goto(`${ADMIN_URL}/content/new?type=post`);
  await page.locator('#field-title').fill(title);
  await page.locator('#field-excerpt').fill('Original excerpt');
  await page.locator('.ProseMirror').click();
  await page.keyboard.type('Original body');
  await page.locator('#status').selectOption('published');
  await page.getByRole('button', { name: 'Create' }).click();
  await expect(page).toHaveURL(/\/content\?type=post$/);

  const other = await context.newPage();
  for (const tab of [page, other]) {
    await tab.goto(editUrl);
    await expect(tab.locator('#field-title')).toHaveValue(title);
  }
  await page.locator('#field-title').fill('Updated article');
  await page.locator('#meta-title').fill('Custom SEO title');
  await page.locator('#meta-description').fill('Custom SEO description');
  await page.getByRole('button', { name: 'Save Changes' }).click();
  await expect(page).toHaveURL(/\/content\?type=post$/);

  await other.locator('#field-excerpt').fill('In progress in the other tab');
  const conflict = other.waitForResponse(
    (res) => res.request().method() === 'PUT' && res.url().endsWith(`/api/content/post/${slug}`)
  );
  await other.getByRole('button', { name: 'Save Changes' }).click();
  expect((await conflict).status()).toBe(409);
  const warning = other.getByRole('alert').filter({ hasText: 'This content has changed' });
  await expect(warning).toBeVisible();
  await expect(warning.getByRole('link')).toHaveAttribute('target', '_blank');
  await expect(other.locator('#field-excerpt')).toHaveValue('In progress in the other tab');
  const current = await request.get(`${API_URL}/api/content/post/${slug}`);
  expect(await current.json()).toMatchObject({
    version: 2,
    fields: { title: 'Updated article', excerpt: 'Original excerpt' },
  });

  await page.goto(`${SITE_URL}/blog/${slug}`);
  await expect(page.getByRole('heading', { name: 'Updated article' })).toBeVisible();
  await expect(page).toHaveTitle('Custom SEO title');
  await expect(page.locator('meta[name="description"]')).toHaveAttribute(
    'content',
    'Custom SEO description'
  );
  await expect(page.locator('meta[property="og:title"]')).toHaveAttribute(
    'content',
    'Custom SEO title'
  );
});

test('page SEO respects legacy defaults, explicit overrides and published translations', async ({
  page,
  request,
}) => {
  const auth = await request.post(`${API_URL}/api/auth/login`, {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  expect(auth.ok()).toBeTruthy();
  const headers = { Authorization: `Bearer ${(await auth.json()).access_token}` };
  const locale = await request.post(`${API_URL}/api/i18n/locales`, {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());

  const slug = `editor-page-${Date.now()}`;
  const created = await request.post(`${API_URL}/api/content/page`, {
    headers,
    data: {
      slug,
      status: 'published',
      fields: {
        title: 'Original page',
        body: '<p>Page</p>',
        meta_title: 'Plugin title',
        meta_description: 'Plugin description',
      },
      meta: { title: 'Original page', description: 'Plugin description' },
    },
  });
  expect(created.status()).toBe(201);
  await page.goto(`${SITE_URL}/${slug}`);
  await expect(page).toHaveTitle('Plugin title');

  await login(page);
  await page.goto(`${ADMIN_URL}/content/edit?type=page&slug=${slug}`);
  await expect(page.locator('#meta-title')).toHaveValue('');
  await page.locator('#meta-title').fill('Editor title');
  await page.locator('#meta-description').fill('Editor description');
  await page.getByRole('button', { name: 'Save Changes' }).click();
  await expect(page).toHaveURL(/\/content\?type=page$/);
  const translation = await request.post(`${API_URL}/api/i18n/content/page/${slug}/translations`, {
    headers,
    data: {
      locale_code: 'ru',
      status: 'published',
      fields: { title: 'Перевод страницы', meta_description: 'Перевод описания' },
    },
  });
  expect(translation.status()).toBe(201);
  // The first request may still see the cached page during ISR revalidation.
  await expect(async () => {
    await page.goto(`${SITE_URL}/${slug}`);
    // Firefox can report a pending navigation during a background cache check.
    await expect
      .poll(() => page.evaluate(() => document.title), { timeout: 1000 })
      .toBe('Editor title');
  }).toPass({ timeout: 20_000 });
  await expect
    .poll(() =>
      page
        .locator('meta[name="description"]')
        .evaluateAll((tags) => tags.map((tag) => tag.getAttribute('content')))
    )
    .toEqual(['Editor description']);
  await page.goto(`${SITE_URL}/ru/${slug}`);
  await expect(page).toHaveTitle('Перевод страницы');
  await expect(page.locator('meta[name="description"]')).toHaveAttribute(
    'content',
    'Перевод описания'
  );
});
