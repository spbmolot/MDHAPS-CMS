import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';

import { test, expect } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL, SITE_URL } from './env';
import { login } from './helpers';

test('a Python plugin enriches an article, a moderator approves a visitor comment and subscribers receive both events', async ({
  page,
  request,
}, info) => {
  test.setTimeout(150_000);
  const session = await request.post(API_URL + '/api/auth/login', {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  const headers = { Authorization: 'Bearer ' + (await session.json()).access_token };
  const plugin = API_URL + '/api/plugins/reading-time';
  const events: { event: string; id: string; signature: string; body: string }[] = [];
  const server = createServer(async (req, res) => {
    let body = '';
    for await (const chunk of req) body += chunk;
    events.push({
      event: String(req.headers['x-webhook-event']),
      id: String(req.headers['x-webhook-event-id']),
      signature: String(req.headers['x-webhook-signature-256']),
      body,
    });
    res.writeHead(204).end();
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const slug = 'discussion-' + Date.now();
  const source = API_URL + '/api/content/post';
  const webhooks = API_URL + '/api/webhooks';
  const url = SITE_URL + '/blog/' + slug;
  const message = 'A reader asks about <b>printing</b> ' + Date.now();
  let subscription = '';
  let enabled = false;
  let created = false;
  try {
    const sync = await request.post(API_URL + '/api/plugins/sync', { headers });
    expect(sync.ok()).toBeTruthy();
    expect((await request.post(plugin + '/enable', { headers })).ok()).toBeTruthy();
    enabled = true;
    const estimate = await request.post(API_URL + '/api/ext/reading-time/estimate', {
      headers,
      data: { text: 'One two three' },
    });
    expect(await estimate.json()).toEqual({ minutes: 1, words: 3 });
    const result = await request.post(source, {
      headers,
      data: {
        slug,
        status: 'published',
        fields: { title: 'Paper and ink', body: '<p>Printing in two colours.</p>' },
      },
    });
    expect(result.status()).toBe(201);
    created = true;
    expect((await result.json()).meta.reading_minutes).toBe(1);
    const hook = await request.post(webhooks, {
      headers,
      data: {
        url: 'http://127.0.0.1:' + (server.address() as AddressInfo).port + '/comments',
        events: ['comment.created', 'comment.approved'],
        filters: { slug },
      },
    });
    expect(hook.status()).toBe(201);
    subscription = (await hook.json()).id;
    await page.goto(url);
    const section = page.getByRole('region', { name: /Comments/ });
    await section.getByLabel('Your name').fill('Nina');
    await section.getByLabel('Comment', { exact: true }).fill(message);
    await section.getByRole('button', { name: 'Send for review' }).click();
    await expect(section.getByRole('status')).toContainText('awaiting review');
    await page.reload();
    // Firefox may flag a cache revalidation as a pending navigation after reload.
    // Read the live discussion before and after moderation.
    const comment = section.getByText(message);
    await expect.poll(() => section.isVisible()).toBe(true);
    await expect.poll(() => comment.count()).toBe(0);
    await login(page);
    await page.goto(ADMIN_URL + '/comments');
    const card = page.getByRole('article').filter({ hasText: message });
    await expect(card).toBeVisible();
    await card.screenshot({ path: info.outputPath('moderation.png') });
    await card.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect(card).toHaveCount(0);
    await page.goto(url);
    await expect.poll(() => comment.isVisible()).toBe(true);
    await expect.poll(() => section.locator('b').count()).toBe(0);
    await expect
      .poll(() => events.map((item) => item.event))
      .toEqual(['comment.created', 'comment.approved']);
    expect(new Set(events.map((item) => item.id)).size).toBe(2);
    for (const event of events) {
      expect(event.signature).toMatch(/^sha256=[a-f0-9]{64}$/);
      expect(event.body).not.toContain(message);
      expect(event.body).not.toContain('Nina');
    }
  } finally {
    server.close();
    if (subscription)
      expect
        .soft((await request.delete(webhooks + '/' + subscription, { headers })).status())
        .toBe(204);
    if (enabled)
      expect.soft((await request.post(plugin + '/disable', { headers })).ok()).toBeTruthy();
    if (created)
      expect.soft((await request.delete(source + '/' + slug, { headers })).ok()).toBeTruthy();
  }
});
