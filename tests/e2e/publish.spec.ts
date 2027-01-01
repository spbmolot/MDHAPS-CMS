import { expect, test } from '@playwright/test';

import { ADMIN_URL, SITE_URL } from './env';
import { login } from './helpers';

// 1x1 PNG
const PIXEL = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64'
);

test('an editor publishes a post with a picture and readers see it on the site', async ({
  page,
}) => {
  const stamp = Date.now();
  const title = `E2E post ${stamp}`;
  const slug = `e2e-post-${stamp}`; // generated from the title

  // The home page gets cached (ISR, 60 s) before the post exists
  await page.goto(SITE_URL);
  await expect(page.getByText(title)).toHaveCount(0);

  await login(page);

  // Write a post
  await page.goto(`${ADMIN_URL}/content/new?type=post`);
  await page.locator('#field-title').fill(title);
  await expect(page.locator('#slug')).toHaveValue(slug);
  await page.locator('.ProseMirror').click();
  await page.keyboard.type('Written by the end-to-end test.');
  await page.locator('#field-tags').fill('e2e, smoke');

  // Featured image: upload through the media library dialog
  await page.getByRole('button', { name: 'Choose…' }).click();
  const dialog = page.getByRole('dialog', { name: 'Media library' });
  await dialog.locator('input[type="file"]').setInputFiles({
    name: 'pixel.png',
    mimeType: 'image/png',
    buffer: PIXEL,
  });
  await expect(dialog).toBeHidden();
  const imageField = page.locator('#field-featured_image');
  await expect(imageField).toHaveValue(/^\/uploads\/.+\.png$/);
  const imageUrl = await imageField.inputValue();

  await page.locator('#status').selectOption('published');
  await page.getByRole('button', { name: 'Create' }).click();
  await expect(page).toHaveURL(/\/content\?type=post$/);
  await expect(page.getByText(title)).toBeVisible();

  // The post page on the site
  await page.goto(`${SITE_URL}/blog/${slug}`);
  await expect(page.getByRole('heading', { name: title })).toBeVisible();
  // Related posts can show the same excerpt after an earlier publication.
  const body = page.locator('article .prose');
  await expect(body.getByText('Written by the end-to-end test.', { exact: true })).toBeVisible();
  await expect(page.getByText('e2e', { exact: true })).toBeVisible();
  await expect(page.getByText('smoke', { exact: true })).toBeVisible();
  const picture = page.locator(`img[src="${imageUrl}"]`);
  await expect(picture).toBeVisible();
  // actually loaded (the file is served through the site, not only referenced)
  await expect.poll(() => picture.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1);

  await page.getByRole('link', { name: 'smoke', exact: true }).click();
  await expect(page).toHaveURL(/\/blog\?tag=smoke$/);
  await expect(page.getByText(title)).toBeVisible();

  // The API's revalidation call refreshes the cached home page without
  // waiting for the 60 s ISR timer
  await expect(async () => {
    await page.goto(SITE_URL);
    await expect(page.getByText(title)).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: 20_000 });
});
