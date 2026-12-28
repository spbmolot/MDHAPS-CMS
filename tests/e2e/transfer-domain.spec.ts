import { readFileSync } from 'node:fs';

import { expect, test, type Page } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, browserResponseHeaders, login } from './helpers';

const site = 'https://migration.example.org/blog';
const get = (page: Page) => (name: string) => page.getByTestId('transfer-' + name);
async function start(page: Page) {
  await login(page);
  await page.setViewportSize({ width: 360, height: 830 });
  await page.goto(ADMIN_URL + '/transfer');
  const field = get(page);
  await expect(field('domain-mode')).toHaveAttribute('aria-pressed', 'true');
  await field('site').fill(site);
  await expect(field('challenge')).toBeDisabled();
  await field('rights').check();
  return field;
}

test('issue and cancel a real WordPress proof and download a static plugin without contacting the source', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const field = await start(page);
  await field('method').selectOption('wordpress');
  await field('site').fill(site + '/news');
  await expect(field('rights')).not.toBeChecked();
  await field('rights').check();
  const response = page.waitForResponse(
    (res) =>
      res.url().endsWith('/api/transfer/domain/challenge') && res.request().method() === 'POST'
  );
  await field('challenge').click();
  const issued = await response;
  expect(issued.ok()).toBe(true);
  const { id, value, target } = await issued.json();
  expect(value).toMatch(/^[a-zA-Z0-9_-]{43}$/);
  expect(target).toBe(site + '/news/wp-json/mdhaps/v1/ownership');
  await expect(field('value')).toHaveText(value);
  await expect(field('target')).toHaveText(target);
  expect(await page.locator('html').evaluate((el) => el.scrollWidth)).toBe(360);
  await expect(field('scan')).toHaveCount(0);
  const pending = page.waitForEvent('download');
  await field('plugin').click();
  const plugin = await pending;
  expect(plugin.suggestedFilename()).toBe('mdhaps-ownership.php');
  const php = readFileSync(await plugin.path(), 'utf8');
  expect(php).toContain('<?php');
  expect(php).not.toContain(value);
  const url = API_URL + '/api/transfer/stage/' + id;
  const deleted = page.waitForResponse(
    (res) => res.url() === url && res.request().method() === 'DELETE'
  );
  await field('cancel').click();
  expect((await deleted).status()).toBe(204);
  expect((await request.get(url, { headers })).status()).toBe(404);
  await expect(field('rights')).not.toBeChecked();
  await expect(field('value')).toHaveCount(0);
});

const id = 'a'.repeat(32);
const token = 'b'.repeat(43);
const photo = site + '/photo.png';
const image = '/api/transfer/stage/' + id + '/media/' + 'b'.repeat(64);

test('domain import blocks scans until proof, polls privately, excludes images and confirms the final selection', async ({
  page,
}) => {
  const requests: string[] = [];
  const writes: unknown[] = [];
  const outside: string[] = [];
  let tries = 0,
    polls = 0;
  await page.route('https://migration.example.org/**', (route) => {
    outside.push(route.request().url());
    return route.abort();
  });
  await page.route('**/api/transfer/**', (route) => {
    const req = route.request();
    const path = req.url().split('/api/transfer/')[1];
    const headers = browserResponseHeaders;
    requests.push(req.method() + ' ' + path);
    const reply = (json: unknown, status = 200) => route.fulfill({ headers, status, json });
    if (path === 'domain/challenge') {
      expect(req.postDataJSON()).toEqual({ site, method: 'dns', rights: true });
      return reply({
        id,
        site,
        method: 'dns',
        target: '_mdhaps.migration.example.org',
        value: 'mdhaps-site-verification=' + token,
        expires_in: 900,
      });
    }
    if (path === 'domain/' + id + '/verify') {
      if (!tries++) return reply({ detail: 'proof_failed' }, 403);
      return reply({ detected: 'wordpress', feed_path: null, expires_in: 1800 });
    }
    if (path === 'domain/' + id + '/scan') {
      expect(req.postDataJSON()).toEqual({
        kind: 'wordpress',
        wp_type: 'posts',
        media: true,
        limit: 2,
      });
      return reply({}, 202);
    }
    if (path === 'stage/' + id) {
      if (req.method() === 'DELETE') return route.fulfill({ headers, status: 204 });
      return reply({ state: polls++ ? 'ready' : 'scanning', requests: polls, expires_in: 1700 });
    }
    if (req.url().endsWith(image)) {
      expect(req.headers()['x-mdhaps-session']).toBe('1');
      return route.fulfill({
        headers,
        contentType: 'image/png',
        body: Buffer.from(
          'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
          'base64'
        ),
      });
    }
    if (path === 'preview' || path === 'apply') {
      const payload = req.postDataJSON();
      expect(payload).toMatchObject({ stage: id, migration: true, rights: true });
      for (const key of ['data', 'format', 'media', 'site'])
        expect(payload).not.toHaveProperty(key);
      const selected = payload.include_media === undefined || payload.include_media.includes(photo);
      const first = {
        index: 0,
        type: 'post',
        slug: 'example',
        media: [photo],
        fields: {
          title: 'First',
          body:
            '<p>Text</p><img src="' +
            photo +
            '">' +
            (selected ? '<img src="' + image + '" alt="Private">' : ''),
        },
      };
      if (path === 'apply') {
        writes.push(payload);
        return reply({ items: [{ ...first, id: 'one' }], media: {} }, 201);
      }
      return reply({
        format: 'wp_rest',
        theme: 'default',
        wp_counts: { posts: { total: 34, included: 2, skipped: 1, remaining: 31 } },
        media: selected ? { [photo]: image } : {},
        items: [
          first,
          {
            ...first,
            index: 1,
            slug: 'another',
            fields: { title: 'Second', body: '<p>Another</p>' },
          },
        ],
      });
    }
    throw new Error(req.url());
  });
  const field = await start(page);
  expect(requests).toEqual([]);
  await field('challenge').click();
  await expect(field('target')).toHaveText('_mdhaps.migration.example.org');
  await field('verify').click();
  await expect(page.getByRole('alert').filter({ hasText: /\S/ })).toBeVisible();
  await expect(field('scan')).toHaveCount(0);
  expect(requests).toEqual(['POST domain/challenge', 'POST domain/' + id + '/verify']);
  await field('verify').click();
  await expect(field('photo')).not.toBeChecked();
  await expect(field('wp-type')).toHaveValue('both');
  await field('wp-type').selectOption('pages');
  await field('wp-type').selectOption('posts');
  await field('limit').fill('2');
  await field('photo').check();
  await field('scan').click();
  await expect(field('plan')).toBeVisible();
  await expect(field('counts-posts').locator('dd')).toHaveText(['34', '2', '1', '31']);
  await expect(field('counts-pages')).toHaveCount(0);
  await expect(field('incomplete')).toBeVisible();
  expect(polls).toBe(2);
  expect(await page.locator('html').evaluate((el) => el.scrollWidth)).toBe(360);
  const revoked: string[] = [];
  await page.exposeFunction('onPrivateImageReleased', (url: string) => revoked.push(url));
  await page.evaluate(() => {
    const revoke = URL.revokeObjectURL.bind(URL);
    URL.revokeObjectURL = (url: string) => {
      revoke(url);
      void (
        window as Window &
          typeof globalThis & { onPrivateImageReleased: (src: string) => Promise<void> }
      ).onPrivateImageReleased(url);
    };
  });
  await field('row-0').locator('summary').first().click();
  await expect(field('preview').locator('img')).toHaveAttribute('src', /^blob:/);
  expect(await field('row-0').getByTestId('transfer-html').textContent()).not.toContain(id);
  const download = page.waitForEvent('download');
  await field('json').click();
  const report = readFileSync(await (await download).path(), 'utf8');
  expect(report).not.toContain(id);
  expect(report).not.toContain(token);
  await field('photos').locator('summary').click();
  const checkbox = field('photos').getByRole('checkbox');
  const firstBlob = (await field('preview').locator('img').getAttribute('src'))!;
  await expect(field('photos').locator('img')).toHaveAttribute('src', firstBlob);
  expect(requests.filter((path) => path.includes('/media/'))).toHaveLength(1);
  await checkbox.uncheck();
  await expect(field('preview').locator('img')).toHaveCount(0);
  await expect(field('photos').locator('img')).toHaveCount(0);
  await expect.poll(() => revoked).toContain(firstBlob);
  await checkbox.check();
  await expect(field('preview').locator('img')).toHaveAttribute('src', /^blob:/);
  await checkbox.uncheck();
  await expect(field('preview').locator('img')).toHaveCount(0);
  expect(requests.filter((path) => path.includes('/media/'))).toHaveLength(2);
  await field('row-1').getByRole('checkbox').uncheck();
  await field('apply').click();
  await field('back').click();
  expect(writes).toHaveLength(0);
  await field('apply').click();
  await field('confirm').click();
  await expect(field('complete')).toBeVisible();
  await expect(field('incomplete')).toBeVisible();
  expect(writes).toEqual([
    {
      stage: id,
      migration: true,
      rights: true,
      confirm: true,
      include_media: [],
      selection: [{ index: 0, slug: 'example' }],
      plan: [{ index: 0, slug: 'example' }],
    },
  ]);
  await expect.poll(() => requests).toContain('DELETE stage/' + id);
  expect(outside).toEqual([]);
});

test('meta, text and API challenges stay inert and a running feed scan can be cancelled', async ({
  page,
}) => {
  let deleted = 0;
  let scans = 0;
  const value = '<meta name="mdhaps-site-verification" content="' + token + '">';
  await page.route('**/api/transfer/**', (route) => {
    const req = route.request();
    const path = req.url().split('/api/transfer/')[1];
    const reply = (json: unknown, status = 200) =>
      route.fulfill({ headers: browserResponseHeaders, status, json });
    if (path === 'domain/challenge') {
      const { method } = req.postDataJSON();
      return reply({
        site,
        id,
        method,
        target: site + '/',
        value: method === 'meta' ? value : token,
        expires_in: 900,
      });
    }
    if (path === 'domain/' + id + '/verify')
      return reply({ detected: 'feed', feed_path: '/blog/feed/', expires_in: 1800 });
    if (path === 'domain/' + id + '/scan') {
      expect(req.postDataJSON()).toEqual({
        kind: 'feed',
        limit: 100,
        media: false,
        feed_path: '/blog/feed/',
      });
      scans++;
      return reply({}, 202);
    }
    if (path === 'stage/' + id) {
      if (req.method() === 'DELETE') {
        deleted++;
        return route.fulfill({ headers: browserResponseHeaders, status: 204 });
      }
      return reply({ requests: 1, state: 'scanning', expires_in: 1700 });
    }
    throw new Error(req.url());
  });
  const field = await start(page);
  for (const method of ['meta', 'file', 'api']) {
    await field('method').selectOption(method);
    await field('rights').check();
    await field('challenge').click();
    await expect(field('value')).toHaveText(method === 'meta' ? value : token);
    await expect(page.locator('meta[name="mdhaps-site-verification"]')).toHaveCount(0);
    if (method === 'api') break;
    await field('cancel').click();
  }
  await field('verify').click();
  await expect(field('path')).toHaveValue('/blog/feed/');
  await expect(field('wp-type')).toHaveCount(0);
  await expect(field('photo')).toHaveCount(0);
  await field('scan').click();
  await expect(page.locator('progress')).toBeVisible();
  await field('cancel').click();
  await expect(field('rights')).not.toBeChecked();
  await expect.poll(() => deleted).toBe(3);
  expect(scans).toBe(1);
});
