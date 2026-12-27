import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, browserResponseHeaders, login } from './helpers';

test('photo studio retries only missing copies and leaves the source untouched', async ({
  page,
  request,
}) => {
  const stamp = 'studio-' + Date.now();
  const headers = await apiHeaders(request);
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-photo-studio');
  await expect(card).toBeVisible();
  const enable = card.getByRole('button', { name: 'Enable' });
  const disable = card.getByRole('button', { name: 'Disable' });
  const wasDisabled = await enable.isVisible();
  if (wasDisabled) await enable.click();
  await expect(disable).toBeVisible();
  const uploads: {
    id: string;
    url: string;
    filename: string;
    width: number;
    height: number;
    mime_type: string;
  }[] = [];
  page.on('response', async (response) => {
    if (response.url().endsWith('/api/media/upload') && response.status() === 201)
      uploads.push(await response.json());
  });
  try {
    await page.goto(ADMIN_URL + '/media');
    const buffer = Buffer.from(
      await page.evaluate(() => {
        const canvas = document.createElement('canvas');
        canvas.width = 800;
        canvas.height = 600;
        const ctx = canvas.getContext('2d')!;
        ctx.fillStyle = '#873cbc';
        ctx.fillRect(100, 100, 600, 400);
        return canvas.toDataURL().split(',')[1];
      }),
      'base64'
    );
    await page
      .locator('input[type=file]')
      .setInputFiles({ name: stamp + '.png', mimeType: 'image/png', buffer });
    await page.getByRole('button', { name: stamp + '.png', exact: true }).click();
    const studio = page.getByRole('button', { name: /Photo studio/ });
    let count = 0;
    await page.route('**/api/media/upload', (route) => {
      if (route.request().method() === 'POST' && ++count === 2)
        return route.fulfill({
          status: 503,
          headers: browserResponseHeaders,
          json: { detail: 'Unavailable' },
        });
      return route.continue();
    });
    await studio.click();
    const details = page.getByRole('complementary', { name: stamp + '.png' });
    await expect(details.getByRole('alert')).toBeVisible();
    await expect(details).toContainText('1/3');
    await studio.click();
    await expect(details).toContainText('3/3');
    await expect(details.getByRole('alert')).toHaveCount(0);
    await expect.poll(() => uploads.length).toBe(4);
    expect(uploads.slice(1).map((i) => [i.filename, i.width, i.height, i.mime_type])).toEqual([
      [stamp + '-cover.jpg', 800, 450, 'image/jpeg'],
      [stamp + '-thumbnail.jpg', 320, 320, 'image/jpeg'],
      [stamp + '-copy.webp', 800, 600, 'image/webp'],
    ]);
    // Simulate an oversized first encode without a large fixture.
    await page.evaluate(() => {
      const encode = HTMLCanvasElement.prototype.toBlob;
      HTMLCanvasElement.prototype.toBlob = function (callback, type, quality) {
        if (type === 'image/webp' && this.width === 800) {
          callback(new Blob([new Uint8Array(10 * 1024 * 1024 + 1)], { type }));
          return;
        }
        encode.call(this, callback, type, quality);
      };
    });
    await studio.click();
    await expect.poll(() => uploads.length).toBe(7);
    expect(uploads[6]).toMatchObject({ width: 600, height: 450, mime_type: 'image/webp' });
    await expect(details).toContainText('3/3');
    expect(new Set(uploads.map((item) => item.url)).size).toBe(7);
    expect(await (await request.get(API_URL + uploads[0].url)).body()).toEqual(buffer);
  } finally {
    for (const item of uploads)
      await request.delete(API_URL + '/api/media/' + item.id, { headers });
    if (wasDisabled) {
      await page.goto(ADMIN_URL + '/plugins');
      await disable.click();
      await expect(enable).toBeVisible();
    }
  }
});
