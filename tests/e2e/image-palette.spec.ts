import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import {
  apiHeaders,
  browserResponseHeaders,
  grantClipboardPermissions,
  login,
  observeClipboardWrites,
} from './helpers';

test('image palette retries, copies both exact HEX codes and can be disabled', async ({
  page,
  request,
  context,
}) => {
  const filename = 'palette-' + Date.now() + '.png';
  const headers = await apiHeaders(request);
  await grantClipboardPermissions(context);
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-image-palette');
  const enable = card.getByRole('button', { name: 'Enable' });
  const disable = card.getByRole('button', { name: 'Disable' });
  await expect(card).toBeVisible();
  const wasDisabled = await enable.isVisible();
  if (wasDisabled) await enable.click();
  await expect(disable).toBeVisible();
  let id: string | undefined;
  try {
    await page.goto(ADMIN_URL + '/media');
    const buffer = Buffer.from(
      await page.evaluate(() => {
        const canvas = document.createElement('canvas');
        canvas.width = 300;
        canvas.height = 300;
        const ctx = canvas.getContext('2d')!;
        ctx.fillStyle = '#00a1ff';
        ctx.fillRect(0, 0, 300, 299);
        ctx.fillStyle = '#fa0bcd';
        ctx.fillRect(299, 299, 1, 1);
        return canvas.toDataURL().split(',')[1];
      }),
      'base64'
    );
    const upload = page.waitForResponse(
      (r) => r.url().endsWith('/api/media/upload') && r.status() === 201
    );
    await page
      .locator('input[type=file]')
      .setInputFiles({ name: filename, mimeType: 'image/png', buffer });
    id = (await (await upload).json()).id;
    const select = page.getByRole('button', { name: filename, exact: true });
    await select.click();
    const details = page.getByRole('complementary', { name: filename });
    const palette = details.getByRole('button', { name: 'Image palette' });
    await page.route(
      '**/api/ext/image-palette/palette',
      (route) =>
        route.fulfill({
          status: 503,
          headers: browserResponseHeaders,
          json: { detail: 'Unavailable' },
        }),
      { times: 1 }
    );
    await palette.click();
    await expect(details.getByRole('alert')).toBeVisible();
    await palette.click();
    const expectWrites = await observeClipboardWrites(page);
    const expected: string[] = [];
    for (const hex of ['#00A1FF', '#FA0BCD']) {
      await details.getByRole('button', { name: 'Copy ' + hex }).click();
      expected.push(hex);
      await expectWrites(expected);
    }
    await expect(details.getByRole('alert')).toHaveCount(0);
    const both = details.getByRole('button', { name: 'Copy 2 HEX' });
    await page.evaluate(() => {
      const write = navigator.clipboard.writeText;
      navigator.clipboard.writeText = async () => {
        navigator.clipboard.writeText = write;
        throw new DOMException('Denied', 'NotAllowedError');
      };
    });
    await both.click();
    await expect(details.getByRole('alert')).toBeVisible();
    await expectWrites(expected);
    await both.click();
    await expect(details.getByRole('alert')).toHaveCount(0);
    await expectWrites([...expected, '#00A1FF #FA0BCD']);

    await page.goto(ADMIN_URL + '/plugins');
    await disable.click();
    await expect(enable).toBeVisible();
    await page.goto(ADMIN_URL + '/media');
    const capabilities = page.waitForResponse(
      (r) => r.url().endsWith('/api/plugins/capabilities') && r.status() === 200
    );
    await select.click();
    const { actions } = await (await capabilities).json();
    expect(actions).not.toContainEqual(expect.objectContaining({ plugin: 'image-palette' }));
    await expect(details).toBeVisible();
    await expect(palette).toHaveCount(0);
  } finally {
    if (id) await request.delete(API_URL + '/api/media/' + id, { headers });
    await page.goto(ADMIN_URL + '/plugins');
    await expect(card).toBeVisible();
    if (wasDisabled && (await disable.isVisible())) await disable.click();
    if (!wasDisabled && (await enable.isVisible())) await enable.click();
    await expect(wasDisabled ? enable : disable).toBeVisible();
  }
});
