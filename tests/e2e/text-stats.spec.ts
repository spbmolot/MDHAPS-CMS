import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

// The admin has no code for this plugin: its window comes from plugin.json alone
test('a window declared in plugin.json counts text, recovers and disappears when disabled', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const plugin = API_URL + '/api/plugins/text-stats';
  const toggle = async (action: 'enable' | 'disable') => {
    expect((await request.post(plugin + '/' + action, { headers })).ok()).toBeTruthy();
  };
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-text-stats');
  await expect(card).toBeVisible();
  const initiallyDisabled = await card.getByRole('button', { name: 'Enable' }).isVisible();
  const posts = API_URL + '/api/content/post';
  const slug = 'text-stats-' + Date.now();
  const created = await request.post(posts, {
    headers,
    data: {
      slug,
      status: 'draft',
      fields: { title: 'Two words', body: '<p>One <b>two</b> three four</p>', excerpt: 'Short' },
    },
  });
  expect(created.status()).toBe(201);
  try {
    if (initiallyDisabled) await toggle('enable');
    await page.goto(ADMIN_URL + '/content/edit?type=post&slug=' + slug);
    const panel = page.locator('details').filter({ hasText: 'Text stats' });
    await panel.locator('summary').click();
    const count = panel.getByRole('button', { name: 'Count' });
    // Other enabled plugins may add text fields of their own
    const rows = panel.getByRole('listitem');
    const row = (field: string) => rows.filter({ hasText: new RegExp('^' + field + ': ') });
    await count.click();
    await expect(row('Title')).toHaveText('Title: 2');
    await expect(row('Excerpt')).toHaveText('Excerpt: 1');
    await expect(row('Content')).toHaveText('Content: 4');

    await panel.getByLabel('Count').selectOption('characters');
    await expect(rows).toHaveCount(0);
    await panel.getByLabel('Skip fields shorter than three words').check();
    await count.click();
    await expect(row('Content')).toHaveText('Content: 18');
    await expect(row('Title')).toHaveCount(0);

    await toggle('disable');
    await count.click();
    await expect(panel.getByRole('alert')).toBeVisible();
    await expect(rows).toHaveCount(0);
    await toggle('enable');
    await count.click();
    await expect(row('Content')).toHaveText('Content: 18');

    await expect(page.locator('#field-excerpt')).toHaveValue('Short');
    await toggle('disable');
    await page.reload();
    await expect(page.locator('#field-excerpt')).toBeVisible();
    await expect(page.getByText('Text stats')).toHaveCount(0);
  } finally {
    await request.delete(posts + '/' + slug, { headers });
    await toggle(initiallyDisabled ? 'disable' : 'enable');
  }
});
