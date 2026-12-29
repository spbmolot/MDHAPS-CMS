import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { browserResponseHeaders, login } from './helpers';

test('editorial queue keeps filters between pages and resets the cursor on change', async ({
  page,
}) => {
  await login(page);
  const cursor = '2026-12-12T10:00:00+00:00/last';
  await page.route(API_URL + '/api/editorial?*', async (route) => {
    const p = new URL(route.request().url()).searchParams;
    const mine = p.get('assigned_to_me') === 'true';
    const state = p.get('state') || 'editing';
    const next = p.get('cursor');
    const title = [mine ? 'Mine' : 'Everyone', state, next ? '2' : '1'].join(' ');
    expect(p.get('paged')).toBe('true');
    expect(p.get('limit')).toBe('30');
    if (next) expect(next).toBe(cursor);
    await route.fulfill({
      headers: browserResponseHeaders,
      json: {
        items: [{ id: 'task', number: 1, title, slug: 'task', type: 'post', state }],
        next_cursor: next ? null : cursor,
      },
    });
  });
  await page.goto(ADMIN_URL + '/content/work');
  const row = (name: string) => page.getByRole('link', { name: new RegExp(name) });
  await expect(row('Everyone editing 1')).toBeVisible();
  const status = page.getByRole('combobox', { name: /Status/ });
  await status.selectOption('review');
  await expect(row('Everyone review 1')).toBeVisible();
  await page.getByRole('checkbox', { name: 'Assigned to me' }).check();
  await expect(row('Mine review 1')).toBeVisible();
  const next = page.getByRole('button', { name: 'Next', exact: true });
  await next.click();
  await expect(row('Mine review 2')).toBeVisible();
  await expect(next).toBeDisabled();
  await page.getByRole('button', { name: 'Previous', exact: true }).click();
  await expect(row('Mine review 1')).toBeVisible();
  await next.click();
  await expect(row('Mine review 2')).toBeVisible();
  await status.selectOption('scheduled');
  await expect(row('Mine scheduled 1')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Previous', exact: true })).toBeDisabled();
});
