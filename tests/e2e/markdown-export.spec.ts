import { readFile } from 'node:fs/promises';

import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('downloads current Markdown and retries after disable without saving', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const toggle = async (action: 'enable' | 'disable') => {
    const response = await request.post(API_URL + '/api/plugins/markdown-export/' + action, {
      headers,
    });
    expect(response.ok()).toBeTruthy();
  };
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-markdown-export');
  await expect(card).toBeVisible();
  const enable = card.getByRole('button', { name: 'Enable' });
  const initiallyDisabled = await enable.isVisible();
  const posts = API_URL + '/api/content/post';
  const slug = 'markdown-' + Date.now();
  const body =
    '<h2>Section</h2><ul><li><p><a href="/guide">Guide</a></p></li></ul>' +
    '<ol><li><p>First</p></li><li><p>Next</p></li></ol>';
  const created = await request.post(posts, {
    headers,
    data: { slug, status: 'draft', fields: { title: 'Original', body } },
  });
  expect(created.status()).toBe(201);
  try {
    if (initiallyDisabled) await enable.click();
    await expect(card.getByRole('button', { name: 'Disable' })).toBeVisible();
    await page.goto(ADMIN_URL + '/content/edit?type=post&slug=' + slug);
    const button = page.getByRole('button', { name: 'Download Markdown' });
    const title = page.locator('#field-title');
    const download = async (heading: string) => {
      await title.fill(heading);
      const pending = page.waitForEvent('download');
      await button.click();
      const file = await pending;
      expect(file.suggestedFilename()).toBe(slug + '.md');
      expect(await readFile(await file.path(), 'utf8')).toBe(
        '# ' + heading + '\n\n## Section\n\n- [Guide](/guide)\n\n1. First\n2. Next\n'
      );
    };
    await download('Статья');
    await toggle('disable');
    await button.click();
    const alert = button.locator('..').getByRole('alert');
    await expect(alert).toBeVisible();
    await expect(title).toHaveValue('Статья');
    await toggle('enable');
    await download('Retry');
    await expect(alert).toHaveCount(0);
    const saved = await request.get(posts + '/' + slug, { headers });
    expect((await saved.json()).fields.title).toBe('Original');
    await toggle('disable');
    const capabilities = page.waitForResponse((res) =>
      res.url().endsWith('/api/plugins/capabilities')
    );
    await page.reload();
    expect((await capabilities).ok()).toBeTruthy();
    await expect(title).toBeVisible();
    await expect(button).toHaveCount(0);
  } finally {
    await toggle(initiallyDisabled ? 'disable' : 'enable');
    await request.delete(posts + '/' + slug, { headers });
  }
});
