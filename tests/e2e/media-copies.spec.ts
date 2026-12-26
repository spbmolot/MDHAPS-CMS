import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('redact, watermark and crop the same photo without overwriting earlier copies', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const plugins = API_URL + '/api/plugins';
  const synced = await request.post(plugins + '/sync', { headers });
  expect(synced.ok()).toBeTruthy();
  const { items }: { items: { slug: string; is_enabled: boolean }[] } = await synced.json();
  const tools = items.filter(({ slug }) =>
    ['photo-studio', 'photo-redaction', 'watermark'].includes(slug)
  );
  expect(tools).toHaveLength(3);
  const toggle = (slug: string, enabled: boolean) =>
    request.post(plugins + '/' + slug + (enabled ? '/enable' : '/disable'), { headers });

  type Upload = { id: string; url: string; filename: string; mime_type: string };
  const uploads: Promise<Upload>[] = [];
  page.on('response', (response) => {
    if (response.url().endsWith('/api/media/upload') && response.status() === 201)
      uploads.push(response.json());
  });
  const stem = 'copies-' + Date.now();
  const original = stem + '.png';
  const redacted = stem + '-redacted.png';
  const signed = stem + '-redacted-watermarked.webp';
  const card = (name: string) => page.getByRole('button', { name, exact: true });
  const media = page.getByRole('navigation').getByRole('link', { name: 'Media', exact: true });
  const details = page.getByRole('complementary', { name: /copies-\d+/ });
  const hide = details.getByRole('button', { name: /Hide details|Скрыть детали/ });
  const sign = details.getByRole('button', { name: /Watermark|Водяной знак/i });
  const studio = details.getByRole('button', { name: /Photo Studio|Фотостудия/i });
  try {
    for (const tool of tools)
      if (!tool.is_enabled) expect((await toggle(tool.slug, true)).ok()).toBeTruthy();

    await login(page);
    await page.goto(ADMIN_URL + '/media');
    const buffer = Buffer.from(
      await page.evaluate(() => {
        const canvas = document.createElement('canvas');
        canvas.width = 800;
        canvas.height = 600;
        const ctx = canvas.getContext('2d')!;
        ctx.fillStyle = '#269678';
        ctx.fillRect(0, 0, 800, 600);
        return canvas.toDataURL().split(',')[1];
      }),
      'base64'
    );
    await page
      .locator('input[type=file]')
      .setInputFiles({ name: original, mimeType: 'image/png', buffer });
    await card(original).click();
    for (const action of [hide, sign, studio]) await expect(action).toHaveCount(1);

    await hide.click();
    const dialog = page.getByRole('dialog', { name: 'Hide details' });
    await dialog.locator('summary').click();
    for (const axis of ['X', 'Y']) {
      await dialog.getByLabel(axis + '1 %').fill('35');
      await dialog.getByLabel(axis + '2 %').fill('65');
    }
    await dialog.getByRole('button', { name: 'Add', exact: true }).click();
    await dialog.getByRole('button', { name: /Save copy/ }).click();
    await expect(dialog).toBeHidden();
    await card(redacted).click();
    const signature = details.getByRole('textbox', { name: 'Watermark' });
    await signature.fill('MDHAPS');

    // Hold the real request open until competing actions can be checked.
    let resume!: () => void;
    const gate = new Promise<void>((resolve) => {
      resume = resolve;
    });
    await page.route('**/api/ext/watermark/stamp', async (route) => {
      if (route.request().method() === 'POST') await gate;
      await route.continue();
    });
    try {
      const [stamp] = await Promise.all([
        page.waitForRequest(
          (r) => r.method() === 'POST' && r.url().endsWith('/api/ext/watermark/stamp')
        ),
        sign.click(),
      ]);
      expect(stamp.postDataJSON()).toEqual({ width: 800, height: 600, text: 'MDHAPS' });
      for (const control of [
        card(original),
        hide,
        studio,
        signature,
        details.getByRole('button', { name: 'Close', exact: true }),
      ])
        await expect(control).toBeDisabled();
    } finally {
      resume();
    }

    await card(signed).click();
    await expect(signature).toHaveValue('');
    await studio.click();
    await expect(details).toContainText('3/3');
    const files = await Promise.all(uploads);
    expect(files.map((file) => file.filename)).toEqual([
      original,
      redacted,
      signed,
      ...['cover.jpg', 'thumbnail.jpg', 'copy.webp'].map(
        (suffix) => stem + '-redacted-watermarked-' + suffix
      ),
    ]);
    expect(new Set(files.map(({ id }) => id)).size).toBe(6);
    expect(new Set(files.map(({ url }) => url)).size).toBe(6);
    expect(files[1].mime_type).toBe('image/png');
    expect(files[2].mime_type).toBe('image/webp');
    expect(await (await request.get(API_URL + files[0].url)).body()).toEqual(buffer);

    // A central mask must survive both lossy encoding and each centered crop.
    const pixels = await page.evaluate(
      async (urls) =>
        Promise.all(
          urls.map(async (url) => {
            const image = new Image();
            image.crossOrigin = 'anonymous';
            image.src = url;
            await image.decode();
            const canvas = document.createElement('canvas');
            const w = (canvas.width = image.naturalWidth);
            const h = (canvas.height = image.naturalHeight);
            const ctx = canvas.getContext('2d')!;
            ctx.drawImage(image, 0, 0);
            const center = Array.from(ctx.getImageData(w / 2, h / 2, 1, 1).data);
            const green = ctx.getImageData(20, 20, 1, 1).data[1];
            const corner = ctx.getImageData(w - 200, h - 90, 200, 90).data;
            let white = 0;
            for (let i = 0; i < corner.length; i += 4) if (corner[i] > 220) white++;
            return { center, green, white };
          })
        ),
      files.slice(1).map(({ url }) => API_URL + url)
    );
    expect(pixels[0].center).toEqual([0, 0, 0, 255]);
    expect(pixels[0].white).toBe(0);
    expect(pixels[1].white).toBeGreaterThan(100);
    expect(pixels[4].white).toBeGreaterThan(100); // Uncropped studio WebP still has the stamp.
    for (const { center, green } of pixels) {
      expect(Math.max(...center.slice(0, 3))).toBeLessThan(12);
      expect(center[3]).toBe(255);
      expect(green).toBeGreaterThan(110);
    }

    // Client navigation must pick up a changed plugin list in the same tab.
    await page.getByRole('navigation').getByRole('link', { name: 'Plugins', exact: true }).click();
    const plugin = page.getByTestId('plugin-watermark');
    await plugin.getByRole('button', { name: 'Disable' }).click();
    await expect(plugin.getByRole('button', { name: 'Enable' })).toBeVisible();
    await media.click();
    await card(original).click();
    await expect(hide).toBeVisible();
    await expect(studio).toBeVisible();
    await expect(sign).toHaveCount(0);
    await expect(signature).toHaveCount(0);
  } finally {
    for (const tool of tools)
      if (!tool.is_enabled || tool.slug === 'watermark')
        expect.soft((await toggle(tool.slug, tool.is_enabled)).ok()).toBeTruthy();
    for (const { id } of await Promise.all(uploads)) {
      expect
        .soft((await request.delete(API_URL + '/api/media/' + id, { headers })).ok())
        .toBeTruthy();
    }
  }
});
