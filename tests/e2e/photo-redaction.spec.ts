import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, browserResponseHeaders, login } from './helpers';

test('redaction saves opaque masks after retry without modifying the original', async ({
  page,
  request,
}) => {
  const stamp = 'redact-' + Date.now();
  const headers = await apiHeaders(request);
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-photo-redaction');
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
    const open = page.getByRole('button', { name: 'Hide details' });
    await open.click();
    const dialog = page.getByRole('dialog', { name: 'Hide details' });
    const save = dialog.getByRole('button', { name: /Save copy/ });
    await expect(save).toBeDisabled();
    const viewport = page.viewportSize()!;
    await page.setViewportSize({ width: 360, height: 800 });
    await expect.poll(() => dialog.evaluate((d) => d.scrollWidth - d.clientWidth)).toBe(0);
    await page.setViewportSize(viewport);
    const drag = async (from: number, to: number) => {
      const box = (await dialog.locator('canvas').boundingBox())!;
      await page.mouse.move(box.x + box.width * from, box.y + box.height * from);
      await page.mouse.down();
      await page.mouse.move(box.x + box.width * to, box.y + box.height * to, { steps: 4 });
      await page.mouse.up();
    };
    const pixelAtCenter = () =>
      dialog
        .locator('canvas')
        .evaluate((canvas: HTMLCanvasElement) =>
          Array.from(canvas.getContext('2d')!.getImageData(400, 300, 1, 1).data)
        );
    await drag(0.4, 0.6);
    await expect(dialog.getByRole('status')).toHaveText('Covered areas · 1');
    expect(await pixelAtCenter()).toEqual([0, 0, 0, 255]);
    await dialog.getByRole('button', { name: 'Undo' }).click();
    await expect(save).toBeDisabled();
    expect(await pixelAtCenter()).toEqual([135, 60, 188, 255]);
    await drag(0.4, 0.6);
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await open.click();
    await expect(save).toBeDisabled();
    await expect(dialog.getByRole('status')).toHaveText('Covered areas · 0');
    expect(await pixelAtCenter()).toEqual([135, 60, 188, 255]);
    await drag(0.01, 0.3);
    await drag(0.9, 0.7);
    await dialog.locator('summary').press('Enter');
    await dialog.getByLabel('X1 %').fill('70');
    await dialog.getByLabel('Y1 %').fill('10');
    await dialog.getByLabel('X2 %').fill('70');
    await dialog.getByLabel('Y2 %').fill('30');
    await save.click();
    await expect(dialog.getByLabel('X2 %')).toBeFocused();
    await expect(dialog.getByLabel('X2 %')).toHaveJSProperty('validationMessage', 'X1 ≠ X2');
    await dialog.getByLabel('X2 %').fill('90');
    await save.click();
    await expect(dialog.getByRole('button', { name: 'Add', exact: true })).toBeFocused();
    await page.keyboard.press('Enter');
    await dialog.locator('summary').press('Enter');
    await expect(dialog.getByRole('status')).toHaveText('Covered areas · 3');
    // An unexpected colour or opacity must never reach the upload endpoint.
    const pluginUrl = '**/api/ext/photo-redaction/redact';
    let plan: unknown;
    await page.route(pluginUrl, (route) => {
      if (route.request().method() !== 'POST') return route.continue();
      plan = route.request().postDataJSON();
      return route.fulfill({
        status: 200,
        headers: browserResponseHeaders,
        json: { approved: 3, fill: 'transparent' },
      });
    });
    await save.click();
    await expect(dialog.getByRole('alert')).toBeVisible();
    expect(plan).toEqual({
      width: 800,
      height: 600,
      areas: [
        expect.any(Object),
        expect.any(Object),
        { left: 560, top: 60, right: 720, bottom: 180 },
      ],
    });
    expect(uploads).toHaveLength(1);
    await page.unroute(pluginUrl);
    let failed = false;
    await page.route('**/api/media/upload', (route) => {
      if (!failed && route.request().method() === 'POST') {
        failed = true;
        return route.fulfill({
          status: 503,
          headers: browserResponseHeaders,
          json: { detail: 'Unavailable' },
        });
      }
      return route.continue();
    });
    await save.click();
    await expect(dialog.getByRole('alert')).toHaveText('Failed to upload');
    expect(failed).toBe(true);
    await save.click();
    await expect(dialog).toBeHidden();
    await expect(page.getByText('Copy saved')).toBeVisible();
    await expect.poll(() => uploads.length).toBe(2);
    expect(uploads[1]).toMatchObject({
      filename: stamp + '-redacted.png',
      width: 800,
      height: 600,
      mime_type: 'image/png',
    });
    expect(uploads[1].url).not.toBe(uploads[0].url);
    expect(await (await request.get(API_URL + uploads[0].url)).body()).toEqual(buffer);
    const pixels = await page.evaluate(async (url) => {
      const image = new Image();
      image.crossOrigin = 'anonymous';
      image.src = url;
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = image.width;
      canvas.height = image.height;
      const ctx = canvas.getContext('2d')!;
      ctx.drawImage(image, 0, 0);
      return [
        [40, 30],
        [160, 120],
        [600, 450],
        [640, 120],
        [560, 60],
        [719, 179],
        [720, 179],
        [559, 120],
        [400, 300],
      ].map(([x, y]) => Array.from(ctx.getImageData(x, y, 1, 1).data));
    }, API_URL + uploads[1].url);
    expect(pixels).toEqual([
      [0, 0, 0, 255],
      [0, 0, 0, 255],
      [0, 0, 0, 255],
      [0, 0, 0, 255],
      [0, 0, 0, 255],
      [0, 0, 0, 255],
      [0, 0, 0, 0],
      [135, 60, 188, 255],
      [135, 60, 188, 255],
    ]);
    await page.goto(ADMIN_URL + '/plugins');
    await disable.click();
    await expect(enable).toBeVisible();
    await page.goto(ADMIN_URL + '/media');
    await page.getByRole('button', { name: stamp + '.png', exact: true }).click();
    await expect(page.getByRole('complementary', { name: stamp + '.png' })).toBeVisible();
    await expect(open).toHaveCount(0);
  } finally {
    for (const item of uploads)
      await request.delete(API_URL + '/api/media/' + item.id, { headers });
    await page.goto(ADMIN_URL + '/plugins');
    await expect(card).toBeVisible();
    const restore = wasDisabled ? disable : enable;
    if (await restore.isVisible()) await restore.click();
    await expect(wasDisabled ? enable : disable).toBeVisible();
  }
});
