import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('follow a broken link to direct and indirect dependencies and cancel deletion', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const url = API_URL + '/api/content/post';
  const created: string[] = [];
  const stamp = Date.now();
  async function post(name: string, body: string) {
    const slug = name + '-' + stamp;
    const result = await request.post(url, {
      headers,
      data: { slug, status: 'published', fields: { title: slug, body } },
    });
    expect(result.status()).toBe(201);
    created.unshift(slug);
    return (await result.json()) as { id: string; slug: string };
  }
  try {
    const target = await post('target', '<p>Reference</p>');
    const source = await post(
      'source',
      '<a href="/blog/' +
        target.slug +
        '">Read</a><a href="/blog/missing-' +
        stamp +
        '?private=hidden">Broken</a>'
    );
    const index = await post('index', '<a href="/blog/' + source.slug + '">Source</a>');
    await login(page);
    await page.goto(ADMIN_URL + '/audit');
    await page.getByTestId('checks-find').fill(source.slug);
    await page.getByTestId('audit-links').click();
    const issue = page.getByTestId('issue-broken_link').filter({ hasText: source.slug });
    await expect(issue).toContainText('/blog/missing-' + stamp);
    await expect(page.getByTestId('audit-ready')).toBeVisible();
    await expect(issue).not.toContainText('hidden');
    await issue.getByRole('link', { name: 'Dependencies', exact: true }).click();
    const edge = page.getByTestId('impact-outgoing').getByTestId('edge-' + target.id);
    await edge.getByRole('link', { name: target.slug }).click();
    const incoming = page.getByTestId('impact-incoming');
    await expect(incoming.getByTestId('edge-' + source.id)).toBeVisible();
    await expect(incoming.getByTestId('edge-' + index.id)).toContainText(source.slug);
    await expect(page.getByTestId('audit-ready')).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByTestId('dependency-map')).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)
    ).toBe(true);
    await page.setViewportSize({ width: 1400, height: 920 });
    await page.goto(ADMIN_URL + '/content?type=post');
    const row = page.getByRole('row').filter({ hasText: target.slug });
    const prompt = page.waitForEvent('dialog').then(async (dialog) => {
      const message = dialog.message();
      await dialog.dismiss();
      return message;
    });
    await row.getByRole('button', { name: 'Delete', exact: true }).click();
    expect(await prompt).toContain(source.slug);
    expect(await prompt).toContain(index.slug);
    await expect(row).toBeVisible();
  } finally {
    for (const slug of created) await request.delete(url + '/' + slug, { headers });
  }
});

test('resume a background audit, retain the previous report on failure and retry only once', async ({
  page,
}) => {
  // Make each intermediate state visible even for an otherwise empty test site.
  let step = 'initial';
  let refreshes = 0;
  await page.route(/\/api\/site-audit(?:[/?]|$)/, async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const url = new URL(route.request().url());
    const audit_status = {
      state:
        step === 'failed' ? 'failed' : ['initial', 'updating'].includes(step) ? 'running' : 'ready',
      mode: step === 'initial' ? 'full' : 'incremental',
      processed: 25,
      total: 100,
      generation: step === 'initial' ? null : step === 'done' ? 'new' : 'old',
      updated_at: step === 'initial' ? null : '2026-05-04T12:00:00Z',
    };
    if (url.pathname.endsWith('/status')) return route.fulfill({ json: { audit_status } });
    if (url.searchParams.get('background') !== 'true') return route.abort();
    if (url.searchParams.get('refresh') === 'true') refreshes++;
    if (step === 'initial') return route.fulfill({ status: 202, json: { audit_status } });
    const links = step === 'done' ? 4 : 8;
    await route.fulfill({
      json: {
        audit_status,
        counts: { links, metadata: 0, headings: 0, languages: 0 },
        checked: 100,
        flagged: links,
        total: links,
        limit: 40,
        languages: ['en'],
        issues: [],
      },
    });
  });
  await login(page);
  await page.goto(ADMIN_URL + '/audit');
  await expect(page.getByTestId('audit-progress')).toContainText('25 / 100');
  await expect(page.getByTestId('audit-findings')).toHaveCount(0);
  await page.reload();
  await expect(page.getByTestId('audit-progress').getByRole('progressbar')).toHaveAttribute(
    'max',
    '100'
  );
  step = 'ready';
  await expect(page.getByTestId('audit-ready')).toBeVisible();
  await expect(page.getByTestId('audit-links')).toContainText('8');
  const refresh = page.getByTestId('audit-refresh');
  step = 'updating';
  await refresh.click();
  await expect(refresh).toBeDisabled();
  await expect(page.getByTestId('audit-previous')).toBeVisible();
  await expect(page.getByTestId('audit-progress')).toContainText('Checking changes');
  await expect(page.getByTestId('audit-links')).toContainText('8');
  step = 'failed';
  await expect(page.getByTestId('audit-failed')).toBeVisible();
  await expect(page.getByTestId('audit-previous')).toBeVisible();
  step = 'done';
  await refresh.click();
  await expect(page.getByTestId('audit-links')).toContainText('4');
  await expect(page.getByTestId('audit-previous')).toHaveCount(0);
  expect(refreshes).toBe(2);
});

test('a stale impact report cannot trigger deletion or open a delayed confirmation', async ({
  page,
}) => {
  const entry = {
    id: 'example',
    title: 'Delete check',
    slug: 'delete-check',
    type: 'post',
    status: 'draft',
    version: 1,
    updated_at: '2026-05-04T12:00:00Z',
  };
  let state = 'running';
  const dialogs: string[] = [];
  page.on('dialog', async (dialog) => {
    dialogs.push(dialog.message());
    await dialog.dismiss();
  });
  await page.route('**/api/editor-content/post?*', (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    return route.fulfill({ json: { items: [entry], total: 1, pages: 1, page: 1, limit: 10 } });
  });
  await page.route(/\/api\/site-audit(?:[/?]|$)/, (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const audit_status = {
      state,
      mode: 'incremental',
      processed: 1,
      total: 10,
      generation: 'old',
      updated_at: null,
    };
    if (new URL(route.request().url()).pathname.endsWith('/status'))
      return route.fulfill({ json: { audit_status } });
    return route.fulfill({ json: { root: entry, affected: [], outgoing: [], audit_status } });
  });
  await login(page);
  await page.goto(ADMIN_URL + '/content?type=post');
  const remove = page
    .getByRole('row')
    .filter({ hasText: entry.title })
    .getByRole('button', { name: 'Delete', exact: true });
  await remove.click();
  const notice = page.getByTestId('delete-check');
  await expect(notice.getByTestId('audit-progress')).toBeVisible();
  await expect(remove).toBeDisabled();
  state = 'ready';
  await expect(notice.getByTestId('audit-ready')).toBeVisible();
  await expect(remove).toBeEnabled();
  state = 'failed';
  await remove.click();
  await expect(notice.getByTestId('audit-failed')).toBeVisible();
  expect(dialogs).toEqual([]);
});
