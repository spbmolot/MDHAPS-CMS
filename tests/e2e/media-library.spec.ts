import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('organize exact duplicate uploads, rebuild WebP and keep both original URLs', async ({
  page,
  request,
}) => {
  test.setTimeout(120000);
  const stamp = Date.now();
  const folder = 'Folder-' + stamp;
  const collection = 'Collection-' + stamp;
  const name = 'first-' + stamp + '.png';
  const copy = 'second-' + stamp + '.png';
  const headers = await apiHeaders(request);
  const ctrl = (id: string) => page.getByTestId('library-' + id);
  const card = page.getByRole('button', { name, exact: true });
  const other = page.getByRole('button', { name: copy, exact: true });
  const groups = API_URL + '/api/media/library/groups';
  const urls: { id: string; url: string }[] = [];
  const create = async (kind: 'folder' | 'collection', value: string) => {
    await ctrl('new').click();
    await ctrl('kind').selectOption(kind);
    await ctrl('name').fill(value);
    await ctrl('save-group').click();
    await expect(ctrl('scope')).toHaveValue(kind + ':' + value);
  };
  const batch = async (action: string) => {
    const result = page.waitForResponse(
      (r) => r.request().method() === 'POST' && r.url().endsWith('/api/media/library/batch')
    );
    await ctrl(action).click();
    expect(await (await result).json()).toEqual({ processed: 2, skipped: [] });
    await expect(ctrl('select-page')).not.toBeChecked();
  };
  await login(page);
  await page.goto(ADMIN_URL + '/media');
  const png = await page.evaluate(() => {
    const c = document.createElement('canvas');
    c.width = 380;
    c.height = 120;
    const g = c.getContext('2d')!;
    g.fillStyle = '#b9e8fe';
    g.fillRect(0, 0, 380, 120);
    g.fillStyle = '#104d79';
    g.font = '24px sans-serif';
    g.fillText('MDHAPS ' + Date.now(), 12, 67);
    return c.toDataURL().split(',')[1];
  });
  const buffer = Buffer.from(png, 'base64');
  try {
    await create('collection', collection);
    await create('folder', folder);
    for (const filename of [name, copy]) {
      const posted = page.waitForResponse(
        (r) => r.request().method() === 'POST' && r.url().endsWith('/api/media/upload')
      );
      await page
        .locator('input[type=file]')
        .setInputFiles({ name: filename, mimeType: 'image/png', buffer });
      const res = await posted;
      expect(res.status()).toBe(201);
      const data = await res.json();
      expect(data.folder).toBe(folder);
      urls.push(data);
      await expect(page.getByRole('button', { name: filename, exact: true })).toBeVisible();
    }
    await ctrl('duplicates').click();
    await expect(ctrl('copy')).toHaveCount(2);
    await ctrl('select-page').check();
    await ctrl('destination').selectOption('collection:' + collection);
    await batch('apply');
    await ctrl('scope').selectOption('collection:' + collection);
    await expect(card).toBeVisible();
    await expect(other).toBeVisible();
    await ctrl('select-page').check();
    await batch('webp');
    await ctrl('select-page').check();
    await ctrl('destination').selectOption('root');
    await batch('apply');
    await page.getByRole('searchbox').fill(name);
    await expect(other).toBeHidden();
    await card.click();
    await expect(page.locator('#media-alt-text')).toBeVisible();
    await expect(page.getByRole('link', { name: '320 × 101' })).toBeVisible();
    await expect(page.getByRole('complementary', { name })).toContainText(collection);
    // A list refresh must only retain the fields this editor actually changed.
    const filePath = '/api/media/' + urls[0].id;
    await page.getByTestId('focal-point').press('ArrowRight');
    const colleague = await request.put(API_URL + filePath, {
      headers,
      data: { alt_text: 'New caption' },
    });
    expect(colleague.ok()).toBeTruthy();
    await page.getByRole('searchbox').fill('first-' + stamp);
    await expect(page.locator('#media-alt-text')).toHaveValue('New caption');
    const savedFocus = page.waitForResponse(
      (r) => r.request().method() === 'PUT' && r.url().endsWith(filePath)
    );
    await page.getByRole('button', { name: 'Save', exact: true }).click();
    const response = await savedFocus;
    expect(response.request().postDataJSON()).toEqual({ focal_point: { x: 0.51, y: 0.5 } });
    expect((await response.json()).alt_text).toBe('New caption');
    await page.setViewportSize({ width: 360, height: 760 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      360
    );
    for (const item of urls) {
      const saved = await (
        await request.get(API_URL + '/api/media/' + item.id, { headers })
      ).json();
      expect(saved.url).toBe(item.url);
      expect(saved.folder).toBeNull();
      expect(await (await request.get(API_URL + item.url)).body()).toEqual(buffer);
    }
  } finally {
    for (const item of urls) await request.delete(API_URL + '/api/media/' + item.id, { headers });
    for (const kind of ['folder', 'collection']) {
      await request.put(groups, {
        headers,
        data: { kind, name: kind === 'folder' ? folder : collection, rename_to: null },
      });
    }
  }
});
