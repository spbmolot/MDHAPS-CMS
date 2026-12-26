import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, browserResponseHeaders, login } from './helpers';

test('watermark retries a failed upload and signs only the new copy', async ({ page, request }) => {
  const stamp = 'signature-' + Date.now();
  const headers = await apiHeaders(request);
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-watermark');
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
        ctx.fillRect(0, 0, 800, 600);
        return canvas.toDataURL().split(',')[1];
      }),
      'base64'
    );
    await page
      .locator('input[type=file]')
      .setInputFiles({ name: stamp + '.png', mimeType: 'image/png', buffer });
    await page.getByRole('button', { name: stamp + '.png', exact: true }).click();

    const details = page.getByRole('complementary', { name: stamp + '.png' });
    const sign = details.getByRole('button', { name: /Watermark/ });
    await expect(sign).toBeDisabled();
    const text = details.getByRole('textbox', { name: 'Watermark' });
    const alert = details.getByRole('alert');
    await text.fill('…');
    await expect(sign).toBeDisabled();
    await expect(text).toHaveAttribute('aria-invalid', 'true');
    await text.fill('a\u202eb');
    await expect(sign).toBeDisabled();
    await text.fill('W'.repeat(64));
    await sign.click();
    await expect(alert).toContainText('Shorten the text');

    // A plugin cannot silently replace the editor's signature.
    await text.fill('  © Пример  ');
    const routeURL = '**/api/ext/watermark/stamp';
    await page.route(routeURL, (route) =>
      route.request().method() === 'POST'
        ? route.fulfill({
            headers: browserResponseHeaders,
            json: { signature: 'Another author', fontSize: 30, padding: 15 },
          })
        : route.continue()
    );
    const sent = page.waitForRequest(
      (req) => req.method() === 'POST' && req.url().endsWith('/api/ext/watermark/stamp')
    );
    await sign.click();
    expect((await sent).postDataJSON()).toEqual({ width: 800, height: 600, text: '© Пример' });
    await expect(alert).toBeVisible();
    await expect.poll(() => uploads.length).toBe(1);
    await page.unroute(routeURL);

    await page.route('**/api/media/upload', (route) =>
      route.request().method() === 'POST'
        ? route.fulfill({
            status: 503,
            headers: browserResponseHeaders,
            json: { detail: 'Unavailable' },
          })
        : route.continue()
    );
    await sign.click();
    await expect(alert).toContainText('Failed to upload file');
    expect(uploads).toHaveLength(1);
    await page.unroute('**/api/media/upload');
    await sign.click();
    await expect(details).toContainText(stamp + '-watermarked.webp');
    await expect(details.getByRole('alert')).toHaveCount(0);
    await expect.poll(() => uploads.length).toBe(2);
    expect(uploads[1]).toMatchObject({
      filename: stamp + '-watermarked.webp',
      width: 800,
      height: 600,
      mime_type: 'image/webp',
    });
    expect(uploads[1].url).not.toBe(uploads[0].url);
    expect(await (await request.get(API_URL + uploads[0].url)).body()).toEqual(buffer);
    const mark = await page.evaluate(async (url) => {
      const image = new Image();
      image.crossOrigin = 'anonymous';
      image.src = url;
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = 250;
      canvas.height = 100;
      const ctx = canvas.getContext('2d')!;
      ctx.drawImage(image, -550, -500);
      const pixels = ctx.getImageData(0, 0, 250, 100).data;
      let white = 0;
      let dark = 0;
      for (let i = 0; i < pixels.length; i += 4) {
        if (pixels[i + 1] > 220) white++;
        if (pixels[i + 2] < 90) dark++;
      }
      return { white, dark };
    }, API_URL + uploads[1].url);
    expect(mark.white).toBeGreaterThan(100);
    expect(mark.dark).toBeGreaterThan(1000);

    const wide = Buffer.from(
      await page.evaluate(() => {
        const canvas = document.createElement('canvas');
        canvas.width = 20000;
        canvas.height = 100;
        return canvas.toDataURL().split(',')[1];
      }),
      'base64'
    );
    const panorama = stamp + '-wide.png';
    await page
      .locator('input[type=file]')
      .setInputFiles({ name: panorama, mimeType: 'image/png', buffer: wide });
    await page.getByRole('button', { name: panorama, exact: true }).click();
    const nextSignature = page.getByRole('textbox', { name: 'Watermark' });
    await expect(nextSignature).toHaveCount(1);
    await expect(nextSignature).toHaveValue('');
    await nextSignature.fill('©');
    await page.getByRole('button', { name: /Watermark/ }).click();
    await expect.poll(() => uploads.length).toBe(4);
    expect(uploads[3]).toMatchObject({ width: 16383, height: 82, mime_type: 'image/webp' });
    expect(await (await request.get(API_URL + uploads[2].url)).body()).toEqual(wide);
    const small = stamp + '-small.png';
    const tiny = Buffer.from(
      await page.evaluate(() => {
        const canvas = document.createElement('canvas');
        canvas.width = 63;
        canvas.height = 128;
        return canvas.toDataURL().split(',')[1];
      }),
      'base64'
    );
    await page.locator('input[type=file]').setInputFiles({
      name: small,
      mimeType: 'image/png',
      buffer: tiny,
    });
    await page.getByRole('button', { name: small, exact: true }).click();
    const smallDetails = page.getByRole('complementary', { name: small });
    await expect(smallDetails).toContainText('64 px');
    await expect(smallDetails.getByRole('button', { name: /Watermark/ })).toHaveCount(0);
    await expect.poll(() => uploads.length).toBe(5);

    await page.goto(ADMIN_URL + '/plugins');
    await disable.click();
    await expect(enable).toBeVisible();
    await page.goto(ADMIN_URL + '/media');
    await page.getByRole('button', { name: stamp + '.png', exact: true }).click();
    await expect(details).toBeVisible();
    await expect(sign).toHaveCount(0);
  } finally {
    for (const item of uploads)
      await request.delete(API_URL + '/api/media/' + item.id, { headers });
    await page.goto(ADMIN_URL + '/plugins');
    const restore = wasDisabled ? disable : enable;
    await expect(card).toBeVisible();
    if (await restore.isVisible()) await restore.click();
    await expect(wasDisabled ? enable : disable).toBeVisible();
  }
});
