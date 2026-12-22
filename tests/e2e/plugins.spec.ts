import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { login } from './helpers';

// The SEO example (examples/plugins/seo), run by the real plugin host
test('an admin turns on the SEO plugin and it fills meta tags and the sitemap', async ({
  page,
  request,
}) => {
  const stamp = Date.now();
  const title = `Plugin post ${stamp}`;
  const slug = `plugin-post-${stamp}`;
  const site = `https://e2e-${stamp}.example`;

  await login(page);

  // The plugin host reports the installed plugin
  await page.goto(`${ADMIN_URL}/plugins`);
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-seo');
  await expect(card).toContainText('SEO');
  await expect(card).toContainText('GET /api/ext/seo/sitemap.xml');
  if (await card.getByRole('button', { name: 'Disable' }).isVisible()) {
    await card.getByRole('button', { name: 'Disable' }).click();
    await expect(card.getByRole('button', { name: 'Enable' })).toBeVisible();
  }

  // Settings form rendered from the plugin's schema
  await card.getByRole('link', { name: 'Settings' }).click();
  await expect(page.locator('#setting-descriptionLength')).toHaveValue('160');
  await page.locator('#setting-siteUrl').fill(site);
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Saved');

  await page.goto(`${ADMIN_URL}/plugins`);
  await page.getByTestId('plugin-seo').getByRole('button', { name: 'Enable' }).click();
  await expect(page.getByTestId('plugin-seo')).toContainText('Active');

  // The plugin's fields appear in the editor; they are left empty on purpose
  await page.goto(`${ADMIN_URL}/content/new?type=post`);
  await expect(page.locator('#field-meta_title')).toBeVisible();
  await page.locator('#field-title').fill(title);
  await page.locator('.ProseMirror').click();
  await page.keyboard.type('Written for the plugin test. It becomes the meta description.');
  await page.locator('#status').selectOption('published');
  await page.getByRole('button', { name: 'Create' }).click();
  await expect(page).toHaveURL(/\/content\?type=post$/);

  // content.beforeSave filled them in...
  const saved = await (await request.get(`${API_URL}/api/content/post/${slug}`)).json();
  expect(saved.fields.meta_title).toBe(title);
  expect(saved.fields.meta_description).toBe(
    'Written for the plugin test. It becomes the meta description.'
  );

  // ...and the theme uses them
  await page.goto(`${SITE_URL}/blog/${slug}`);
  await expect(page).toHaveTitle(title);
  await expect(page.locator('meta[name="description"]')).toHaveAttribute(
    'content',
    'Written for the plugin test. It becomes the meta description.'
  );

  // A public plugin route through the API
  const sitemap = await request.get(`${API_URL}/api/ext/seo/sitemap.xml`);
  expect(sitemap.status()).toBe(200);
  expect(sitemap.headers()['content-type']).toContain('application/xml');
  expect(await sitemap.text()).toContain(`<loc>${site}/blog/${slug}</loc>`);
});
