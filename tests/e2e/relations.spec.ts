import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('find a related article by title in a list, keep its slug, inspect its backlinks', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  const headers = await apiHeaders(request);
  const stamp = Date.now();
  const kind = 'related_' + stamp;
  const title = 'River walk ' + stamp;
  const target = 'tour-' + stamp;
  const api = API_URL + '/api';
  const types = api + '/content-types';
  const content = api + '/content/';
  const links = content + kind + '/selected';
  const article = content + 'post/' + target;
  const schema = await request.post(types, {
    headers,
    data: {
      name: kind,
      label: 'Related pages',
      fields: [
        {
          name: 'links',
          type: 'array',
          label: 'Related articles',
          item: { type: 'relation', relation_type: 'post' },
        },
      ],
    },
  });
  expect(schema.status(), await schema.text()).toBe(201);
  try {
    const source = await request.post(content + 'post', {
      headers,
      data: { slug: target, status: 'draft', fields: { title, body: 'Trip' } },
    });
    expect(source.status(), await source.text()).toBe(201);
    const { id } = await source.json();
    await login(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(ADMIN_URL + '/content/new?type=' + kind);
    await page.locator('#slug').fill('selected');
    await page.getByTestId('add-item-links').click();
    const raw = page.locator('[id="field-links.0"]');
    await page.getByTestId('relation-find-field-links.0').click();
    const query = page.getByTestId('relation-query-field-links.0');
    await expect(query).toBeFocused();
    await query.fill(title.toLowerCase());
    const option = page.getByTestId('relation-option-post-' + target);
    await expect(option).toContainText(title);
    await expect(raw).toHaveValue('');
    await option.click();
    await expect(raw).toHaveValue(target);
    await page.getByTestId('relation-find-field-links.0').click();
    await query.fill('Do not persist searches');
    await query.press('Escape');
    await expect(raw).toHaveValue(target);
    await expect(query).toHaveCount(0);
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page).toHaveURL(ADMIN_URL + '/content?type=' + kind);
    const saved = await (await request.get(links, { headers })).json();
    expect(saved.fields.links).toEqual([target]);
    await page.goto(ADMIN_URL + '/dependencies?id=' + id);
    await expect(page.getByTestId('edge-' + saved.id)).toContainText('links[0]');
    await expect(page.getByTestId('audit-ready')).toBeVisible();
  } finally {
    await request.delete(links, { headers });
    await request.delete(article, { headers });
    await request.delete(types + '/' + kind, { headers });
  }
});

test('deletion shows live forms, lost translations and working copies before confirmation', async ({
  page,
}) => {
  const entry = {
    id: 'demo',
    title: 'House project',
    slug: 'house',
    type: 'service',
    status: 'published',
    version: 1,
    updated_at: '2026-05-04T12:00:00Z',
  };
  await login(page);
  await page.route('**/api/editor-content/service?*', (route) =>
    route.request().method() === 'GET'
      ? route.fulfill({ json: { items: [entry], total: 1, pages: 1, page: 1, limit: 10 } })
      : route.continue()
  );
  await page.route('**/api/site-audit/impact/demo?*', (route) =>
    route.request().method() === 'GET'
      ? route.fulfill({
          json: {
            root: entry,
            affected: [
              {
                ...entry,
                id: 'page',
                type: 'page',
                slug: 'catalog',
                title: 'Showroom',
                working_copy: true,
                locales: ['fr'],
              },
            ],
            outgoing: [],
            audit_status: {
              state: 'ready',
              mode: 'incremental',
              processed: 1,
              total: 1,
              generation: 'current',
              updated_at: null,
            },
            deletion: {
              forms: [{ title: { en: 'Book here' }, slug: 'book', blocked: true }],
              forms_total: 1,
              blocked_total: 1,
              translations: [{ locale: 'es', status: 'published' }],
            },
          },
        })
      : route.continue()
  );
  await page.goto(ADMIN_URL + '/content?type=service');
  const row = page.getByRole('row').filter({ hasText: entry.title });
  const prompt = page.waitForEvent('dialog').then(async (dialog) => {
    const message = dialog.message();
    await dialog.dismiss();
    return message;
  });
  await row.getByRole('button', { name: 'Delete', exact: true }).click();
  const message = await prompt;
  for (const text of [
    'Showroom',
    'fr',
    'Working copy',
    'Book here',
    'without a required choice',
    'deleted · es',
  ])
    expect(message).toContain(text);
  await expect(row).toBeVisible();
});
