import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { browserResponseHeaders, login } from './helpers';

test('site operators can check services and queue work without mistaking a failed cache request for success', async ({
  page,
}, testInfo) => {
  test.setTimeout(180_000);
  await login(page);
  const statusUrl = API_URL + '/api/health/operations';
  const cacheUrl = API_URL + '/api/revalidate/all';
  const panel = page.getByTestId('site-operations');
  const statusResponse = () =>
    page.waitForResponse(
      (response) => response.url() === statusUrl && response.request().method() === 'GET'
    );
  const actionResponse = (url: string) =>
    page.waitForResponse(
      (response) => response.url() === url && response.request().method() === 'POST'
    );
  const first = statusResponse();
  await page.goto(ADMIN_URL + '/settings');
  const snapshot = await first;
  expect(snapshot.status()).toBe(200);
  const services = await snapshot.json();
  for (const name of ['redis', 'meilisearch']) {
    const label = services[name] ? 'Connected' : 'Disconnected';
    await expect(panel.getByTestId('service-' + name)).toContainText(label);
  }
  for (const channel of ['search', 'theme', 'webhooks']) {
    await expect(
      panel
        .getByTestId('jobs-' + channel)
        .locator('dd')
        .first()
    ).toHaveText(
      String(channel === 'webhooks' ? services.webhooks.pending : services.jobs[channel].pending)
    );
  }
  const next = statusResponse();
  await panel.getByRole('button', { name: 'Refresh', exact: true }).click();
  expect((await next).status()).toBe(200);
  await expect(panel).toHaveAttribute('aria-busy', 'false');
  await panel.evaluate((node) => node.scrollIntoView({ block: 'center' }));
  await panel.screenshot({ path: testInfo.outputPath('operations.png') });

  const retry = actionResponse(statusUrl + '/retry');
  await panel.getByTestId('retry-jobs').click();
  const count = (await (await retry).json()).scheduled;
  await expect(panel.getByRole('status')).toContainText('Scheduled ' + count);

  const clear = panel.getByTestId('refresh-pages');
  const cache = actionResponse(cacheUrl);
  await clear.click();
  expect((await cache).status()).toBe(200);
  await expect(panel.getByRole('status')).toContainText('page cache was refreshed');

  // Exercise the non-success UI without bringing down the theme used by other tests.
  await page.route(cacheUrl, async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    await route.fulfill({
      status: 502,
      headers: browserResponseHeaders,
      json: { detail: { queued: true, failed: ['/'], revalidated: [] } },
    });
  });
  await clear.click();
  await expect(panel.getByRole('alert')).toContainText('queued for retry');
  await expect(panel.getByRole('status')).toHaveCount(0);
  await page.unroute(cacheUrl);

  page.once('dialog', (dialog) => dialog.accept());
  const reindex = actionResponse(statusUrl + '/reindex');
  await panel.getByTestId('reindex').click();
  expect((await reindex).status()).toBe(202);
  await expect(panel.getByRole('status')).toContainText('index rebuild is queued');
  await expect(panel).toHaveAttribute('aria-busy', 'false');
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await panel.evaluate((node) => node.scrollWidth <= node.clientWidth + 1)).toBe(true);
});
