import { readFileSync } from 'node:fs';
import path from 'node:path';

import { expect, test, type Page } from '@playwright/test';

import { test as appearanceTest } from './appearance';
import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, browserResponseHeaders, login } from './helpers';

// Let the browser read the exact fixture bytes without a driver-specific disk handle.
function sample(name: string) {
  return {
    name,
    mimeType: name.endsWith('.xml') ? 'application/xml' : 'application/json',
    buffer: readFileSync(path.resolve('examples/migration', name)),
  };
}

async function loseAccess(page: Page, times: number) {
  await page.evaluate((remaining) => {
    const read = File.prototype.arrayBuffer;
    File.prototype.arrayBuffer = async function () {
      if (--remaining === 0) File.prototype.arrayBuffer = read;
      throw new DOMException('Missing local file', 'NotFoundError');
    };
  }, times);
}

function watchPreviews(page: Page) {
  const previews: string[] = [];
  page.on('request', (req) => {
    if (req.method() === 'POST' && new URL(req.url()).pathname === '/api/transfer/preview')
      previews.push(req.url());
  });
  return previews;
}

function tool(page: Page) {
  return (name: string) => page.getByTestId('transfer-' + name);
}

async function download(page: Page, format: 'csv' | 'json') {
  const pending = page.waitForEvent('download');
  await tool(page)(format).click();
  const file = await pending;
  expect(file.suggestedFilename()).toBe('mdhaps-migration.' + format);
  return readFileSync(await file.path(), 'utf8');
}

async function shot(page: Page, name: string) {
  if (process.env.VISUAL_SCREENSHOTS)
    await page.screenshot({
      path: path.join(process.env.VISUAL_SCREENSHOTS, name + '.png'),
      animations: 'disabled',
    });
}

test('detect CMS exports, inspect cleaned text and resolve WordPress URL conflicts without overwriting', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  const get = tool(page);
  const headers = await apiHeaders(request);
  const key = Date.now();
  const slug = 'wp-migration-' + key;
  const first = 'https://archive.example.org/news/' + slug;
  const second = 'https://archive.example.org/stories/' + slug;
  const media = 'https://archive.example.org/photo.png';
  const file = {
    name: 'wordpress.json',
    mimeType: 'application/json',
    buffer: Buffer.from(
      JSON.stringify([
        {
          type: 'post',
          slug,
          id: key,
          status: 'publish',
          link: first,
          title: { rendered: '=1+1' },
          content: {
            rendered:
              '<p>Studio <strong>notes</strong></p><img src="' +
              media +
              '"><script>window.foreign=true</script>',
          },
        },
        {
          type: 'post',
          slug,
          id: key + 1,
          status: 'publish',
          link: second,
          title: { rendered: 'Morning light' },
          content: { rendered: '<p>Windows face east.</p>' },
        },
        {
          type: 'post',
          slug: 'private-' + key,
          id: key + 2,
          status: 'private',
          title: { rendered: 'Hidden' },
          content: { rendered: 'Private text' },
        },
      ])
    ),
  };
  await login(page);
  await page.setViewportSize({ width: 1440, height: 1100 });
  await page.goto(ADMIN_URL + '/transfer');
  await get('file-mode').click();
  await get('rights').check();
  await expect(get('format')).toBeVisible();
  await shot(page, 'migration-upload');
  await get('file').setInputFiles(file);
  await expect(page.locator('span').filter({ hasText: /^WordPress REST API$/ })).toBeVisible();
  await expect(get('filter-conflicts')).toContainText('1');
  await expect(get('filter-skipped')).toContainText('1');
  await expect(get('row-2').getByRole('checkbox')).toBeDisabled();
  await expect(get('row-0').getByTestId('transfer-warnings')).toBeVisible();
  await get('row-0').locator('summary').nth(1).click();
  await expect(get('row-0').getByTestId('transfer-html')).toContainText('Studio');
  await expect(get('row-0').getByTestId('transfer-html')).not.toContainText('<script');
  await expect(get('row-0').locator('script,img')).toHaveCount(0);
  await get('row-0').locator('summary').nth(1).click();
  await get('clear').click();
  await expect(get('apply')).toBeDisabled();
  await get('search').fill('Morning light');
  await expect(get('row-0')).toHaveCount(0);
  await expect(get('row-1')).toBeVisible();
  await get('search').clear();
  await get('ready').click();
  await expect(get('row-0').getByRole('checkbox')).toBeChecked();
  await expect(get('row-1').getByRole('checkbox')).not.toBeChecked();
  await shot(page, 'migration-review');
  await page.setViewportSize({ width: 360, height: 900 });
  expect(await page.locator('html').evaluate((el) => el.scrollWidth)).toBe(360);
  await get('filter-conflicts').click();
  await expect(get('row-0')).toHaveCount(0);
  await get('suggest').click();
  await get('filter-all').click();
  const other = await page.locator('#import-slug-1').inputValue();
  expect(other).not.toBe(slug);
  await expect(get('row-1').getByRole('checkbox')).toBeChecked();
  await page.locator('#import-slug-1').fill(slug);
  await expect(get('apply')).toBeDisabled();
  await page.locator('#import-slug-1').fill(other);
  await expect(get('apply')).toBeEnabled();
  const content = (address: string) => API_URL + '/api/content/post/' + address;
  for (const address of [slug, other])
    expect((await request.get(content(address), { headers })).status()).toBe(404);
  try {
    await get('apply').click();
    await get('confirm').click();
    await expect(get('complete')).toContainText(other);
    await expect(get('complete')).toContainText(first);
    await expect(get('complete')).toContainText(second);
    expect(await download(page, 'csv')).toContain('"\'=1+1"');
    const json = JSON.parse(await download(page, 'json'));
    expect(json).toHaveLength(3);
    expect(json[0]).toMatchObject({
      status: 'created',
      source_url: first,
      target_url: '/blog/' + slug,
      media: [media],
    });
    expect(json[1]).toMatchObject({
      status: 'created',
      source_url: second,
      target_url: '/blog/' + other,
    });
    expect(json[2]).toMatchObject({ status: 'skipped' });
    await get('restart').click();
    await get('rights').check();
    await get('file').setInputFiles(file);
    await expect(get('filter-imported')).toContainText('2');
    await expect(get('row-1')).toContainText(other);
    await expect(get('apply')).toBeDisabled();
    for (const address of [slug, other]) {
      expect(await (await request.get(content(address), { headers })).json()).toMatchObject({
        status: 'draft',
        version: 1,
      });
    }
  } finally {
    for (const address of [slug, other]) await request.delete(content(address), { headers });
  }
});

test('a disk export opens a preview or offers re-selection before any request', async ({
  page,
}) => {
  const get = tool(page);
  await login(page);
  await page.goto(ADMIN_URL + '/transfer');
  await get('file-mode').click();
  await get('rights').check();
  const previews = watchPreviews(page);
  await get('file').setInputFiles(path.resolve('examples/migration/atom.xml'));
  const unavailable = page.getByRole('alert').filter({
    hasText: 'The browser could not read the file. Select it again.',
  });
  await expect(get('plan').or(unavailable)).toBeVisible();
  if (await unavailable.isVisible()) {
    expect(previews).toHaveLength(0);
    await expect(get('file')).toHaveValue('');
    await get('file').setInputFiles(sample('atom.xml'));
  }
  await expect(get('plan')).toBeVisible();
  await expect(page.getByText('Atom', { exact: true })).toBeVisible();
  await expect(get('row-0')).toBeVisible();
  expect(previews).toHaveLength(1);
});

test('leaving while a local export is being read cancels its preview', async ({ page }) => {
  const get = tool(page);
  await page.setViewportSize({ width: 1440, height: 980 });
  await login(page);
  await page.goto(ADMIN_URL + '/transfer');
  await get('file-mode').click();
  await get('rights').check();
  const previews = watchPreviews(page);
  await page.evaluate(() => {
    const read = File.prototype.arrayBuffer;
    File.prototype.arrayBuffer = async function () {
      File.prototype.arrayBuffer = read;
      const bytes = await read.call(this);
      await new Promise<void>((resolve) => {
        document.documentElement.dataset.reading = 'pending';
        window.addEventListener('release-file', () => resolve(), { once: true });
      });
      return bytes;
    };
  });
  await get('file').setInputFiles(sample('ghost.json'));
  await expect(page.locator('html')).toHaveAttribute('data-reading', 'pending');
  await page.locator('#workspace-sidebar a[href$="/profile"]').click();
  await expect(page.getByTestId('profile-language')).toBeVisible();
  await expect(get('file')).toHaveCount(0);
  await page.evaluate(() => {
    if (document.documentElement.dataset.reading !== 'pending')
      throw new Error('Page was replaced');
    window.dispatchEvent(new Event('release-file'));
  });
  await page.goBack();
  await expect(get('file-mode')).toBeVisible();
  expect(previews).toHaveLength(0);
});

test('unreadable and invalid UTF-8 files stay local and can be selected again', async ({
  page,
}) => {
  const get = tool(page);
  await login(page);
  await page.goto(ADMIN_URL + '/transfer');
  await get('file-mode').click();
  await get('rights').check();
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  const previews = watchPreviews(page);
  await loseAccess(page, 2);
  const file = sample('ghost.json');
  await get('file').setInputFiles(file);
  await expect(
    page
      .getByRole('alert')
      .filter({ hasText: 'The browser could not read the file. Select it again.' })
  ).toBeVisible();
  await expect(get('file')).toHaveValue('');
  await get('file').setInputFiles({ ...file, buffer: Buffer.from([0xc3, 0x28]) });
  await expect(
    page.getByRole('alert').filter({ hasText: 'Check the export format and file limits.' })
  ).toBeVisible();
  await expect(get('file')).toHaveValue('');
  expect(previews).toHaveLength(0);
  await loseAccess(page, 1);
  await get('file').setInputFiles(file);
  await expect(get('row-0')).toContainText('Лаборатория цвета');
  await expect(
    page.getByRole('alert').filter({ hasText: 'Check the export format and file limits.' })
  ).toHaveCount(0);
  expect(previews).toHaveLength(1);
});

test('retry a rejected file as Ghost and preview provided source examples on a narrow screen', async ({
  page,
}) => {
  test.setTimeout(90_000);
  const get = tool(page);
  await login(page);
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto(ADMIN_URL + '/transfer');
  await get('file-mode').click();
  await get('rights').check();
  await get('format').selectOption('csv');
  await get('file').setInputFiles(sample('ghost.json'));
  await expect(page.getByRole('alert').filter({ hasText: /\S/ })).toBeVisible();
  await get('format').selectOption('ghost');
  await expect(get('row-0')).toContainText('Лаборатория цвета');
  await expect(get('row-1')).toContainText('Workshop hours');
  await get('row-1').locator('summary').first().click();
  await expect(get('preview')).toContainText('Visit our open workshop');
  expect(await page.locator('html').evaluate((el) => el.scrollWidth)).toBe(375);
  for (const [file, format] of [
    ['atom.xml', 'Atom'],
    ['rss.xml', 'RSS'],
    ['jsonfeed.json', 'JSON Feed'],
    ['drupal.json', 'Drupal'],
    ['joomla.json', 'Joomla'],
    ['wordpress-rest.json', 'WordPress REST API'],
  ]) {
    await test.step(`Preview ${file}`, async () => {
      await get('restart').click();
      await get('rights').check();
      const [response] = await Promise.all([
        page.waitForResponse(
          (res) =>
            new URL(res.url()).pathname === '/api/transfer/preview' &&
            res.request().method() === 'POST',
          { timeout: 15_000 }
        ),
        get('file').setInputFiles(sample(file)),
      ]);
      expect(response.status(), `Preview of ${file}`).toBe(200);
      await expect(get('plan')).toBeVisible();
      await expect(page.getByText(format, { exact: true })).toBeVisible();
      await expect(get('row-0')).toBeVisible();
    });
  }
});

test('a lost response requires a fresh preview, then only uncommitted rows are sent with the full URL map', async ({
  page,
}) => {
  test.setTimeout(90_000);
  const get = tool(page);
  const rows = Array.from({ length: 52 }, (_, index) => ({
    index,
    type: 'post',
    slug: 'sample-' + index,
    fields: { title: 'Sample ' + index, body: '<p>Body</p>' },
    target_url: '/blog/sample-' + index,
  }));
  const applied: number[][] = [];
  const committed = new Set<number>();
  let checks = 0;
  await login(page);
  await page.goto(ADMIN_URL + '/transfer');
  await get('file-mode').click();
  await get('rights').check();
  await page.route('**/api/transfer/preview', (route) => {
    const body = route.request().postDataJSON();
    expect(body).toMatchObject({ migration: true, rights: true, format: checks ? 'csv' : 'auto' });
    if (checks) expect(body.plan).toHaveLength(52);
    checks++;
    return route.fulfill({
      headers: browserResponseHeaders,
      json: {
        format: 'csv',
        theme: 'default',
        items: rows.map((row) => (committed.has(row.index) ? { ...row, issue: 'imported' } : row)),
      },
    });
  });
  await page.route('**/api/transfer/apply', async (route) => {
    const { plan, selection, migration, rights, confirm } = route.request().postDataJSON();
    expect(migration).toBe(true);
    expect(rights).toBe(true);
    expect(confirm).toBe(true);
    expect(plan).toHaveLength(52);
    const indices = selection.map((item: { index: number }) => item.index);
    applied.push(indices);
    for (const index of indices) committed.add(index);
    if (applied.length === 1) {
      await expect(get('progress')).toHaveAttribute('max', '52');
      return route.abort('connectionreset');
    }
    return route.fulfill({
      headers: browserResponseHeaders,
      status: 201,
      json: { items: indices.map((i: number) => ({ ...rows[i], id: String(i) })) },
    });
  });
  await get('file').setInputFiles({
    name: 'batch.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(
      'type,slug,title,body\n' +
        rows.map((row) => 'post,' + row.slug + ',' + row.fields.title + ',Body').join('\n')
    ),
  });
  await get('apply').click();
  await get('confirm').click();
  await expect(page.getByRole('alert').filter({ hasText: /\S/ })).toBeVisible();
  await expect(get('apply')).toBeDisabled();
  expect(checks).toBe(1);
  expect(applied).toHaveLength(1);
  expect(applied[0]).toHaveLength(50);
  await get('recheck').click();
  await expect(get('filter-imported')).toContainText('50');
  await expect(get('row-0').getByRole('checkbox')).toBeDisabled();
  expect(checks).toBe(2);
  await get('apply').click();
  await get('confirm').click();
  await expect(get('complete')).toContainText('sample-51');
  expect(applied).toHaveLength(2);
  expect(applied[1]).toEqual([50, 51]);
  const report = JSON.parse(await download(page, 'json'));
  expect(report[0].status).toBe('imported');
  expect(report[51].status).toBe('created');
});

test('only WordPress REST parts can be combined, in stable file order', async ({ page }) => {
  const get = tool(page);
  const part = (name: string, n: number) => ({
    name,
    mimeType: 'application/json',
    buffer: Buffer.from(
      JSON.stringify([
        {
          type: 'post',
          id: n,
          slug: 'wp-part-' + n,
          status: 'publish',
          title: { rendered: 'Part ' + n },
          content: { rendered: '<p>Body</p>' },
        },
      ])
    ),
  });
  await login(page);
  await page.goto(ADMIN_URL + '/transfer');
  await get('file-mode').click();
  await get('rights').check();
  const first = part('part-000002.json', 2);
  const last = part('part-000010.json', 10);
  const previews: string[] = [];
  page.on('request', (request) => {
    if (request.method() === 'POST' && request.url().endsWith('/transfer/preview'))
      previews.push(request.postDataJSON().format);
  });
  await get('file').setInputFiles([first, part('manifest.json', 3)]);
  await expect(page.getByRole('alert').filter({ hasText: 'part-*.json' })).toBeVisible();
  expect(previews).toHaveLength(0);
  await loseAccess(page, 1);
  await get('file').setInputFiles([last, first]);
  await expect(get('row-0')).toContainText('Part 2');
  await expect(get('row-1')).toContainText('Part 10');
  expect(previews).toEqual(['wp_rest']);
});

appearanceTest(
  'changing language keeps the selected drafts and the plan in memory',
  async ({ page, preferences }) => {
    const get = tool(page);
    await login(page);
    await page.setViewportSize({ width: 1440, height: 1180 });
    await page.goto(ADMIN_URL + '/transfer');
    await get('file-mode').click();
    await get('rights').check();
    await expect(get('format')).toBeVisible();
    await page.getByRole('button', { name: 'Language' }).click();
    await page.getByRole('option', { name: 'Русский' }).click();
    await expect.poll(preferences).toMatchObject({ locale: 'ru' });
    await expect(page.locator('html')).toHaveAttribute('lang', 'ru');
    await shot(page, 'migration-start-ru');
    await get('file').setInputFiles(sample('wordpress-rest.json'));
    await expect(get('row-0')).toContainText('Книги & свет');
    await expect(get('apply')).toContainText('Создать черновики');
    await get('row-1').getByRole('checkbox').uncheck();
    await get('row-0').locator('summary').first().click();
    await expect(get('preview')).toContainText('Новый читальный уголок');
    await shot(page, 'migration-plan-ru');
    await page.getByRole('button', { name: 'Язык', exact: true }).click();
    await page.getByRole('option', { name: 'English' }).click();
    await expect.poll(preferences).toMatchObject({ locale: 'en' });
    await expect(get('row-0').getByRole('checkbox')).toBeChecked();
    await expect(get('row-1').getByRole('checkbox')).not.toBeChecked();
    await expect(get('apply')).toContainText('Create drafts');
  }
);
