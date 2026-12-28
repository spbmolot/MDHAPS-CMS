import { createHash, randomUUID } from 'node:crypto';
import { mkdir, rm, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import path from 'node:path';

import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('WordPress imports local media once, keeps alternative text and never requests the source image', async ({
  page,
  request,
}, testInfo) => {
  test.setTimeout(120_000);
  const get = (name: string) => page.getByTestId('transfer-' + name);
  const headers = await apiHeaders(request);
  const folder = testInfo.outputPath('wp-export');
  const stem = 'wp-photo-' + randomUUID();
  const addresses = [stem + '-first', stem + '-second'];
  const drafts = addresses.map((slug) => API_URL + '/api/content/post/' + slug);
  const published = new Set<string>();
  const publicUploads: string[] = [];
  page.on('request', (req) => {
    if (req.url().endsWith('/api/media/upload')) publicUploads.push(req.url());
  });
  async function library(): Promise<{ url: string; id: string }[]> {
    return (await (await request.get(API_URL + '/api/media?limit=100', { headers })).json()).items;
  }
  // A loopback stand-in for the old site observes both server-side downloads
  // and browser requests without depending on a third party or network access.
  const remote: string[] = [];
  const server = createServer((req, res) => {
    remote.push(req.url ?? '');
    res.writeHead(404).end();
  });
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  try {
    const bound = server.address();
    if (!bound || typeof bound === 'string') throw new Error('Missing loopback port');
    const origin = 'http://127.0.0.1:' + bound.port;
    page.on('request', (outgoing) => {
      if (outgoing.url().startsWith(origin + '/')) remote.push(outgoing.url());
    });
    // Encode a unique image per run to avoid touching existing library items.
    const png = Buffer.from(
      await page.evaluate(() => {
        const canvas = document.createElement('canvas');
        canvas.width = 64;
        canvas.height = 48;
        const ctx = canvas.getContext('2d')!;
        const pixels = ctx.createImageData(canvas.width, canvas.height);
        crypto.getRandomValues(pixels.data);
        ctx.putImageData(pixels, 0, 0);
        return canvas.toDataURL('image/png').split(',')[1];
      }),
      'base64'
    );
    const digest = createHash('sha256').update(png).digest('hex');
    const filename = 'media/' + digest + '.png';
    const links = addresses.map((slug) => origin + '/wp-content/uploads/' + slug + '.png');
    await mkdir(path.join(folder, 'media'), { recursive: true });
    await writeFile(path.join(folder, filename), png);
    await writeFile(
      path.join(folder, 'media-map.json'),
      JSON.stringify(Object.fromEntries(links.map((url) => [url, filename])))
    );

    await login(page);
    await page.goto(ADMIN_URL + '/transfer');
    await get('file-mode').click();
    for (const [i, slug] of addresses.entries()) {
      if (i) await get('restart').click();
      await get('rights').check();
      const alt = 'Лес & озеро ' + (i + 1);
      const img = '<img src="' + links[i] + '" alt="' + alt.replace('&', '&amp;') + '">';
      await get('file').setInputFiles({
        name: 'part-00000' + (i + 1) + '.json',
        mimeType: 'application/json',
        buffer: Buffer.from(
          JSON.stringify([
            {
              type: 'post',
              id: i + 1,
              slug,
              status: 'publish',
              link: origin + '/' + slug,
              title: { rendered: 'Workshop ' + (i + 1) },
              content: { rendered: '<p>A view of the lake</p>' + img },
            },
          ])
        ),
      });
      const preview = get('row-0').locator('summary').first();
      await preview.click();
      await expect(get('preview')).toContainText('A view of the lake');
      await expect(get('preview').locator('img')).toHaveCount(0);
      await preview.click();
      await get('media').locator('summary').click();
      await get('media-folder').setInputFiles(folder);
      await expect(get('media-consent')).toBeVisible();
      await expect(get('media-upload')).toBeDisabled();
      expect(publicUploads).toHaveLength(0);
      await get('media-consent').check();
      if (!i && process.env.VISUAL_SCREENSHOTS)
        await page.screenshot({
          path: path.join(process.env.VISUAL_SCREENSHOTS, 'migration-media.png'),
          animations: 'disabled',
        });
      const staged = page.waitForResponse(
        (response) =>
          /\/transfer\/stage\/[a-f0-9]{32}\/media$/.test(response.url()) &&
          response.request().method() === 'POST'
      );
      const before = await library();
      const revised = page.waitForResponse(
        (response) =>
          response.url().endsWith('/api/transfer/preview') && response.request().method() === 'POST'
      );
      await get('media-upload').click();
      const refreshed = await revised;
      expect(refreshed.ok()).toBeTruthy();
      const raw = await staged;
      expect(raw.ok()).toBeTruthy();
      expect(raw.request().headers()['content-type']).toBe('image/png');
      const body = refreshed.request().postDataJSON();
      const privateUrl = body.media[links[i]];
      const item = (await refreshed.json()).items[0];
      expect(privateUrl).toMatch(
        new RegExp('^/api/transfer/stage/' + body.stage + '/media/[a-f0-9]{64}$')
      );
      // Chromium streams File bodies. Check the sanitized bytes kept by the API.
      const stagedFile = await request.get(API_URL + privateUrl, { headers });
      expect(stagedFile.ok()).toBe(true);
      const hash = createHash('sha256')
        .update(await stagedFile.body())
        .digest('hex');
      expect(privateUrl).toBe('/api/transfer/stage/' + body.stage + '/media/' + hash);
      expect(body.media).toEqual({ [links[i]]: privateUrl });
      expect(body.rights).toBe(true);
      expect((await library()).map((x) => x.id)).toEqual(before.map((x) => x.id));
      expect((await request.get(API_URL + privateUrl)).ok()).toBe(false);
      expect(item.media).toEqual([links[i]]);
      expect(item.warnings).not.toContain('media');
      await expect(get('media-status')).toContainText('1 / 1');
      await expect(get('apply')).toBeEnabled();
      await preview.click();
      const image = get('preview').locator('img');
      await expect(image).toHaveAttribute('alt', alt);
      await expect.poll(() => image.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBe(64);
      await expect(image).toHaveAttribute('src', /^blob:/);
      await get('apply').click();
      await expect(get('confirm')).toBeVisible();
      expect((await library()).map((x) => x.id)).toEqual(before.map((x) => x.id));
      const saved = page.waitForResponse(
        (response) =>
          response.url().endsWith('/api/transfer/apply') && response.request().method() === 'POST'
      );
      const cleared = page.waitForResponse(
        (response) =>
          response.url().endsWith('/api/transfer/stage/' + body.stage) &&
          response.request().method() === 'DELETE'
      );
      await get('confirm').click();
      const applied = await saved;
      expect(applied.ok()).toBe(true);
      expect(applied.request().postDataJSON()).toMatchObject({
        confirm: true,
        rights: true,
        stage: body.stage,
      });
      const url = (await applied.json()).media[links[i]];
      expect(url).toMatch(/^\/uploads\//);
      published.add(url);
      expect(published.size).toBe(1);
      expect(publicUploads).toHaveLength(0);
      expect((await cleared).ok()).toBe(true);
      expect((await request.get(API_URL + privateUrl, { headers })).ok()).toBe(false);
      await expect(get('complete')).toContainText(slug);
      const draft = await (await request.get(drafts[i], { headers })).json();
      expect(draft.status).toBe('draft');
      expect(draft.fields.body).toContain(img.replace(links[i], url));
      expect(draft.fields.body).not.toContain(origin);
      expect(remote).toEqual([]);
    }
  } finally {
    server.close();
    await rm(folder, { recursive: true, force: true });
    for (const url of drafts) await request.delete(url, { headers });
    for (const upload of (await library()).filter((item) => published.has(item.url)))
      expect
        .soft((await request.delete(API_URL + '/api/media/' + upload.id, { headers })).ok())
        .toBeTruthy();
  }
});
