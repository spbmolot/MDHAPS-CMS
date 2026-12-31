import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

test('a focal point stays on the WebP cover when the post is cropped', async ({
  page,
  request,
}, testInfo) => {
  test.setTimeout(120_000);
  await login(page);
  await page.goto(`${ADMIN_URL}/media`);
  const stamp = Date.now();
  const name = `focus-${stamp}.png`;
  // A real raster with a small subject off centre. No dependency on an external image server.
  const png = await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 900;
    canvas.height = 450;
    const ctx = canvas.getContext('2d')!;
    const sky = ctx.createLinearGradient(0, 0, 0, 450);
    sky.addColorStop(0, '#635eac');
    sky.addColorStop(0.7, '#ee9371');
    sky.addColorStop(1, '#fbe6ba');
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, 900, 450);
    ctx.fillStyle = '#ffebaf';
    ctx.beginPath();
    ctx.arc(720, 180, 80, 0, 2 * Math.PI);
    ctx.fill();
    ctx.fillStyle = '#3f456d';
    ctx.beginPath();
    ctx.moveTo(0, 140);
    ctx.quadraticCurveTo(380, 450, 900, 315);
    ctx.lineTo(900, 450);
    ctx.lineTo(0, 450);
    ctx.fill();
    ctx.fillStyle = '#273459';
    ctx.beginPath();
    ctx.moveTo(0, 330);
    ctx.quadraticCurveTo(480, 465, 900, 270);
    ctx.lineTo(900, 450);
    ctx.lineTo(0, 450);
    ctx.fill();
    return canvas.toDataURL('image/png').split(',')[1];
  });

  const uploadResponse = page.waitForResponse(
    (res) => res.request().method() === 'POST' && res.url().endsWith('/api/media/upload')
  );
  await page.locator('input[type=file]').setInputFiles({
    name,
    mimeType: 'image/png',
    buffer: Buffer.from(png, 'base64'),
  });
  const upload = await uploadResponse;
  expect(upload.status()).toBe(201);
  const media = await upload.json();
  const card = page.getByRole('button', { name, exact: true });
  await card.click();
  const picker = page.getByTestId('focal-point');
  await expect(page.getByRole('link', { name: '900 × 450' })).toBeVisible();
  await expect(card.locator('img')).toHaveAttribute('src', /\/320\.webp$/);
  const rect = await picker.boundingBox();
  expect(rect).not.toBeNull();
  await picker.click({ position: { x: rect!.width * 0.8, y: rect!.height * 0.4 } });
  await picker.press('ArrowLeft');
  await page.locator('#media-alt-text').fill('Sun above purple hills');
  const put = page.waitForResponse(
    (res) => res.request().method() === 'PUT' && res.url().endsWith('/api/media/' + media.id)
  );
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  const saved = await (await put).json();
  expect(saved.focal_point.x).toBeCloseTo(0.79, 1);
  expect(saved.focal_point.y).toBeCloseTo(0.4, 1);
  expect(saved.alt_text).toBe('Sun above purple hills');
  await expect(page.getByText('Saved', { exact: true })).toBeVisible();
  await picker
    .locator('..')
    .locator('..')
    .screenshot({ path: testInfo.outputPath('focal-point.png') });

  const headers = await apiHeaders(request);
  const post = `${API_URL}/api/content/post`;
  const slug = `media-post-${stamp}`;
  const created = await request.post(post, {
    headers,
    data: {
      slug,
      status: 'published',
      fields: {
        title: name,
        body: '<p>At dusk</p>',
        featured_image: media.url,
      },
    },
  });
  expect(created.status()).toBe(201);
  try {
    await page.goto(`${SITE_URL}/blog/${slug}`);
    const img = page.locator(`picture img[src="${media.url}"]`);
    await expect(img).toBeVisible();
    await expect
      .poll(() => img.evaluate((el: HTMLImageElement) => el.currentSrc))
      .toMatch(/\.webp$/);
    await expect
      .poll(() => img.evaluate((el: HTMLImageElement) => el.naturalWidth))
      .toBeGreaterThan(0);
    const point = await img.evaluate((el) => getComputedStyle(el).objectPosition);
    expect(point.split(' ').map(parseFloat)[0] / 100).toBeCloseTo(saved.focal_point.x);
    expect(point.split(' ').map(parseFloat)[1] / 100).toBeCloseTo(saved.focal_point.y);
    await expect(page.locator('picture source').first()).toHaveAttribute(
      'srcset',
      /320w, .*640w, .*900w/
    );
    await page.goto(`${ADMIN_URL}/media`);
    await card.click();
    await expect(page.locator('#media-alt-text')).toHaveValue('Sun above purple hills');
    await page.getByRole('button', { name: 'Reset', exact: true }).click();
    await page.getByRole('button', { name: 'Save', exact: true }).click();
    await expect(page.getByText('Saved', { exact: true })).toBeVisible();
    await expect(async () => {
      await page.goto(`${SITE_URL}/blog/${slug}`);
      // Firefox can report a pending navigation during a background cache check.
      await expect
        .poll(
          () =>
            img.evaluateAll((images) =>
              images.map((image) => getComputedStyle(image).objectPosition)
            ),
          { timeout: 1000 }
        )
        .toEqual(['50% 50%']);
    }).toPass({ timeout: 20000 });
  } finally {
    await request.delete(post + '/' + slug, { headers });
    await request.delete(`${API_URL}/api/media/${media.id}`, { headers });
  }
});
