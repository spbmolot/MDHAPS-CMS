import { expect, test } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL, SITE_URL } from './env';
import { login } from './helpers';

test('build a page, preview its draft, publish, translate, search and restore its blocks', async ({
  page,
  request,
}, testInfo) => {
  // This covers a complete editorial session, including setup and multiple logins.
  test.setTimeout(150_000);
  const session = await request.post(`${API_URL}/api/auth/login`, {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  expect(session.ok()).toBeTruthy();
  const headers = { Authorization: `Bearer ${(await session.json()).access_token}` };
  const endpoint = `${API_URL}/api/content-types/page`;
  const original = await request.get(endpoint, { headers });
  expect(original.ok()).toBeTruthy();
  const { fields } = await original.json();
  const originalFields = fields.filter((f: { source?: string }) => !f.source);
  expect(originalFields.some((f: { name: string }) => f.name === 'blocks')).toBeFalsy();
  const locale = await request.post(`${API_URL}/api/i18n/locales`, {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());
  const stamp = Date.now();
  const slug = `studio-${stamp}`;
  const url = `${SITE_URL}/${slug}`;
  const api = `${API_URL}/api/content/page/${slug}`;
  const title = `Studio ${stamp}`;
  const marker = `letterpress${stamp}`;
  const input = (path: string) => page.locator(`[id="field-blocks.${path}"]`);
  const add = (name: string) => page.getByTestId(`add-block-blocks-${name}`).click();

  await login(page);
  await page.goto(`${ADMIN_URL}/settings/content-types/page`);
  await page.getByTestId('apply-page-blocks').click();
  const schema = page.locator('#page-blocks');
  const limit = schema.getByLabel('Maximum items').first();
  await expect(limit).toHaveValue('40');
  await limit.fill('5');
  try {
    await page.getByRole('button', { name: 'Review changes' }).click();
    await page.getByRole('button', { name: 'Save Changes' }).click();
    await expect(page).toHaveURL(/\/settings\/content-types$/);
    await page.goto(`${ADMIN_URL}/content/new?type=page`);
    await page.locator('#field-title').fill(title);
    await add('hero');
    await input('0.title').fill('An open studio');
    await page.getByTestId('add-object-blocks.0.button').click();
    await input('0.button.label').fill('Browse articles');
    await input('0.button.url').fill('/blog');
    await add('features');
    await page.getByTestId('add-item-blocks.1.items').click();
    await page.getByTestId('toggle-blocks.1').click();
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(input('1.items.0.title')).toHaveAttribute('aria-invalid', 'true');
    await input('1.items.0.title').fill(marker);
    await page.getByTestId('duplicate-blocks.1.items.0').click();
    await input('1.items.1.title').fill('Paper');
    await page.getByTestId('move-up-blocks.1.items.1').click();
    await expect(input('1.items.0.title')).toHaveValue('Paper');
    const drag = async (from: string, to: string) => {
      const handle = page.getByTestId('drag-blocks.' + from);
      // Keep both handles in view. Scrolling between pointer down and dragstart
      // can leave the cursor at the original coordinates in Chromium.
      await handle.evaluate((el) => el.scrollIntoView({ block: 'center' }));
      await handle.dragTo(page.getByTestId('drag-blocks.' + to));
    };
    // Two expanded text areas can place the target under the sticky toolbar.
    // Check that the collapsed state follows each item through both moves.
    const firstItem = page.getByTestId('toggle-blocks.1.items.0');
    const secondItem = page.getByTestId('toggle-blocks.1.items.1');
    await firstItem.click();
    await secondItem.click();
    await drag('1.items.0', '1.items.1');
    await expect(firstItem).toContainText(marker);
    await expect(secondItem).toContainText('Paper');
    await drag('1.items.1', '1.items.0');
    await expect(firstItem).toContainText('Paper');
    await firstItem.click();
    await secondItem.click();
    await expect(input('1.items.0.title')).toHaveValue('Paper');
    await page.getByTestId('duplicate-blocks.1').click();
    await page.getByTestId('remove-blocks.2').click();
    await add('text');
    await input('2.title').fill('Working hours');
    await page
      .locator('[data-field-path="blocks.2.body"] .ProseMirror')
      .fill('Saturdays from ten.');
    await page.getByTestId('move-up-blocks.2').click();
    await expect(input('1.title')).toHaveValue('Working hours');
    await add('gallery');
    await page.getByTestId('add-item-blocks.3.items').click();
    await input('3.items.0.alt').fill('Ink sample');
    await page
      .locator('[data-field-path="blocks.3.items.0.image"]')
      .getByRole('button', { name: 'Choose…' })
      .click();
    const dialog = page.getByRole('dialog', { name: 'Media library' });
    await dialog.locator('input[type="file"]').setInputFiles({
      name: 'ink.png',
      mimeType: 'image/png',
      buffer: Buffer.from(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
        'base64'
      ),
    });
    await expect(dialog).toBeHidden();
    await add('cta');
    await input('4.title').fill('Print with us');
    await input('4.button.label').fill('Contact the studio');
    await input('4.button.url').fill('mailto:studio@example.org');
    await expect(page.getByTestId('add-block-blocks-text')).toBeDisabled();
    await expect(page.getByTestId('duplicate-blocks.0')).toBeDisabled();
    for (const index of [0, 1, 2, 3, 4]) {
      await page.getByTestId(`toggle-blocks.${index}`).click();
    }
    // A long move inserts at the target, preserving all intermediate rows.
    await drag('4', '1');
    await expect(page.getByTestId('toggle-blocks.1')).toContainText('Print with us');
    await expect(page.getByTestId('toggle-blocks.2')).toContainText('Working hours');
    await drag('1', '4');
    await expect(page.getByTestId('toggle-blocks.4')).toContainText('Print with us');
    await page
      .locator('[data-field-path="blocks"]')
      .screenshot({ path: testInfo.outputPath('builder.png') });
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page).toHaveURL(/\/content\?type=page$/);
    const token = await request.post(`${api}/preview-token`, { headers });
    expect(token.ok()).toBeTruthy();
    expect((await request.get(api)).status()).toBe(404);
    await page.goto(`${url}?preview_token=${(await token.json()).preview_token}`);
    await expect(page.getByRole('heading', { name: 'An open studio' })).toBeVisible();
    await expect(page.getByText('Saturdays from ten.')).toBeVisible();
    await expect(page.locator('[data-block]')).toHaveCount(5);
    await page.goto(`${ADMIN_URL}/content/edit?type=page&slug=${slug}`);
    await expect(input('2.items.1.title')).toHaveValue(marker);
    await input('0.title').fill('Welcome to the studio');
    await page.locator('#status').selectOption('published');
    await page.getByRole('button', { name: 'Save Changes' }).click();
    await expect(page).toHaveURL(/\/content\?type=page$/);

    await page.goto(url);
    await expect(page.getByRole('heading', { name: 'Welcome to the studio' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Browse articles' })).toHaveAttribute(
      'href',
      '/blog'
    );
    await expect(page.getByRole('link', { name: 'Contact the studio' })).toHaveAttribute(
      'href',
      'mailto:studio@example.org'
    );
    const image = page.getByRole('img', { name: 'Ink sample' });
    await image.scrollIntoViewIfNeeded();
    await expect.poll(() => image.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBe(1);
    const order = () =>
      page
        .locator('[data-block]')
        .evaluateAll((els) => els.map((el) => el.getAttribute('data-block')));
    expect(await order()).toEqual(['hero', 'text', 'features', 'gallery', 'cta']);
    await page.screenshot({ fullPage: true, path: testInfo.outputPath('published-page.png') });
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      390
    );
    await page.setViewportSize({ width: 1280, height: 720 });
    await expect
      .poll(
        async () => {
          const response = await request.get(`${API_URL}/api/search`, {
            params: { q: marker, content_type: 'page' },
          });
          const result = await response.json();
          return result.hits?.some((hit: { slug: string }) => hit.slug === slug);
        },
        { timeout: 60_000 }
      )
      .toBe(true);

    await page.goto(`${ADMIN_URL}/content/edit?type=page&slug=${slug}`);
    await page.getByRole('button', { name: /Version History/ }).click();
    await page.getByRole('button', { name: 'Compare with current' }).click();
    await expect(page.getByText('fields.blocks.0.title', { exact: true })).toBeVisible();
    await expect(page.getByText('− v1 An open studio', { exact: true })).toBeVisible();
    await expect(page.getByText('+ v2 Welcome to the studio', { exact: true })).toBeVisible();
    await page.getByRole('button', { name: /Translations/ }).click();
    await page.getByRole('button', { name: /Русский/ }).click();
    const translation = page.getByTestId('translation-editor');
    const translatedTitle = translation.locator('[id="translation-blocks.0.title"]');
    await expect(translatedTitle).toHaveValue('Welcome to the studio');
    await translatedTitle.fill('Открытая мастерская');
    await translation.getByTestId('remove-blocks.1').click();
    await translation.getByTestId('translation-status').selectOption('published');
    await translation.getByRole('button', { name: 'Save translation' }).click();
    await expect(translation).toBeHidden();
    await page.goto(`${SITE_URL}/ru/${slug}`);
    await expect(page.getByRole('heading', { name: 'Открытая мастерская' })).toBeVisible();
    expect(await order()).toEqual(['hero', 'features', 'gallery', 'cta']);

    const restored = await request.post(`${api}/versions/1/restore?expected_version=2`, {
      headers,
    });
    expect(restored.status()).toBe(200);
    // Restore commits before its background invalidation finishes. Rendering in
    // that window can repopulate the full route cache with the previous version.
    // The theme's pending count includes both queued and running jobs.
    await expect
      .poll(async () => {
        const operations = await request.get(`${API_URL}/api/health/operations`, { headers });
        expect(operations.status()).toBe(200);
        return operations.json();
      })
      .toMatchObject({ jobs: { theme: { pending: 0 } } });
    await expect(async () => {
      await page.goto(url);
      // Firefox may report a background cache revalidation as a second document
      // navigation. Check the rendered heading without waiting for that navigation.
      const heading = page.getByRole('heading', { name: 'An open studio', exact: true });
      await expect.poll(() => heading.isVisible(), { timeout: 1500 }).toBe(true);
      expect(await page.getByRole('heading', { name: 'Welcome to the studio' }).count()).toBe(0);
    }).toPass({ timeout: 20_000 });
    expect(await order()).toEqual(['hero', 'text', 'features', 'gallery', 'cta']);
  } finally {
    // Remove data using the new blocks before returning to the original schema.
    const removed = await request.delete(api, { headers });
    expect([204, 404]).toContain(removed.status());
    const reset = await request.put(endpoint, { headers, data: { fields: originalFields } });
    expect(reset.ok()).toBeTruthy();
  }
});

test('create and reopen a nested schema in content type settings', async ({ page }) => {
  const name = `catalog_${Date.now()}`;
  await login(page);
  await page.goto(`${ADMIN_URL}/settings/content-types/new`);
  await page.getByPlaceholder('e.g. Blog Post', { exact: true }).fill('Catalog');
  await page.getByPlaceholder('e.g. blog_post', { exact: true }).fill(name);
  const editor = page.locator('#page-blocks');
  const names = editor.getByLabel('Field Name', { exact: true });
  const labels = editor.getByLabel('Label', { exact: true });
  const types = editor.getByRole('combobox', { name: 'Field type' });
  const fill = async (index: number, title: string) => {
    await names.nth(index).fill(title.toLowerCase());
    await labels.nth(index).fill(title);
  };
  await editor.getByRole('button', { name: 'Add Field' }).click();
  await fill(0, 'Sections');
  await types.nth(0).selectOption('blocks');
  await fill(1, 'Cards');
  await fill(2, 'Products');
  await types.nth(1).selectOption('array');
  await fill(3, 'Brand');
  await types.nth(2).selectOption('object');
  await fill(4, 'Style');
  await types.nth(3).selectOption('select');
  await editor.getByLabel('Options', { exact: false }).fill('Classic\nModern');
  await editor.getByRole('button', { name: 'Add block type' }).click();
  await fill(5, 'Quote');
  await fill(6, 'Author');
  await page.getByRole('button', { name: 'Create', exact: true }).click();
  await expect(page).toHaveURL(/\/settings\/content-types$/);
  await page.goto(`${ADMIN_URL}/settings/content-types/${name}`);
  await expect(editor.locator('summary')).toHaveCount(2);
  await editor.locator('summary').first().click();
  await expect(names.nth(4)).toHaveValue('style');
  await expect(editor.getByLabel('Options', { exact: false })).toHaveValue('Classic\nModern');
  await expect(types.nth(1)).toHaveValue('array');
  await expect(types.nth(2)).toHaveValue('object');
});
