import { expect, test, type Page } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL } from './env';
import { apiHeaders } from './helpers';

// This test provisions real installations. Use a dedicated panel database and FLEET_DIR.
// The directory and its client accounts belong to the disposable test environment.
test.skip(process.env.E2E_FLEET !== '1', 'Set E2E_FLEET=1 for the isolated agency installation');

const fleet = API_URL + '/api/fleet';
const panel = ADMIN_URL + '/sites';

async function signIn(page: Page, email: string, password: string, brand?: string) {
  await page.goto(ADMIN_URL + '/login');
  if (brand) await expect(page.getByTitle(brand, { exact: true })).toBeVisible();
  await page.locator('#email').fill(email);
  await page.locator('#password').fill(password);
  await page.locator('button[type=submit]').click();
  await expect(page).toHaveURL(/\/(dashboard|sites)(\?.*)?$/);
  if (!page.url().startsWith(panel)) await page.goto(panel);
}

test('agency provisions isolated templates and restricts client visibility and actions', async ({
  page,
  request,
  browser,
}, info) => {
  test.setTimeout(300_000);
  const stamp = Date.now();
  const journal = 'journal-' + stamp;
  const studio = 'studio-' + stamp;
  const brand = 'Molotilo ' + stamp;
  const email = 'customer' + stamp + '@example.org';
  const password = 'Temporary!A' + stamp;
  const headers = await apiHeaders(request);
  const snapshot = async () => {
    const response = await request.get(fleet, { headers });
    expect(response.ok()).toBeTruthy();
    return response.json();
  };
  const before = await snapshot();
  expect(before).toMatchObject({ enabled: true, manage: true });
  const first = await request.post(fleet + '/sites', {
    headers,
    data: { id: journal, name: 'Journal ' + stamp, template: 'default' },
    timeout: 120_000,
  });
  expect(first.status()).toBe(201);
  expect(await first.json()).toMatchObject({ id: journal, template: 'default' });
  const client = await browser.newPage({ viewport: { width: 390, height: 844 } });
  const target = fleet + '/sites/' + studio;
  const pick = (id: string) => page.getByTestId('fleet-' + id);
  const waitFor = (url: string, method: string) =>
    page.waitForResponse(
      (response) => response.url() === url && response.request().method() === method,
      { timeout: 120_000 }
    );
  const details = pick('details');
  try {
    await signIn(page, ADMIN_EMAIL, ADMIN_PASSWORD);
    await pick('create').click();
    await pick('template-studio').click();
    await pick('name').fill('Studio ' + stamp);
    await pick('id').fill(studio);
    const made = waitFor(fleet + '/sites', 'POST');
    await pick('submit').click();
    const result = await made;
    expect(result.status()).toBe(201);
    expect(await result.json()).toMatchObject({ id: studio, template: 'studio' });
    await expect(details).toHaveAttribute('data-site', studio);
    const launch = pick('startup');
    await launch.locator('summary').click();
    await expect(launch.locator('code')).toContainText('$env:FLEET_DIR/sites/' + studio);
    await launch.getByRole('button', { name: 'Bash' }).click();
    await expect(launch.locator('code')).toContainText('$FLEET_DIR/sites/' + studio);
    await pick('site-' + journal).click();
    await expect(details).toHaveAttribute('data-site', journal);
    await pick('site-' + studio).click();
    await expect(details).toHaveAttribute('data-site', studio);

    await pick('tab-domains').click();
    const domain = studio + '.example.org';
    await pick('domain').fill(domain);
    const attached = waitFor(target + '/actions', 'POST');
    await pick('action-domain').click();
    expect(await (await attached).json()).toMatchObject({ domain, certificate_status: 'pending' });
    const checked = waitFor(target + '/actions', 'POST');
    await pick('action-certificate').click();
    expect(await (await checked).json()).toMatchObject({ domain, certificate_status: 'pending' });
    await pick('domain').fill('');
    const detached = waitFor(target + '/actions', 'POST');
    await pick('action-domain').click();
    expect(await (await detached).json()).toMatchObject({
      domain: null,
      certificate_status: 'none',
    });

    await pick('tab-backups').click();
    const backedUp = waitFor(target + '/actions', 'POST');
    await pick('action-backup').click();
    const saved = await backedUp;
    expect(saved.ok()).toBeTruthy();
    const site = await saved.json();
    expect(site.backups).toBeGreaterThan(0);
    expect(site.last_backup_at).toBeTruthy();
    const { sites } = await snapshot();
    expect(sites.find((s: { id: string }) => s.id === journal).backups).toBe(0);

    await pick('tab-access').click();
    await pick('new-client').click();
    await pick('client-name').fill('client_' + stamp);
    await pick('client-email').fill(email);
    await pick('client-password').fill(password);
    const registration = waitFor(fleet + '/clients', 'POST');
    await pick('client-create').click();
    const registered = await registration;
    expect(registered.ok()).toBeTruthy();
    const clientId = (await registered.json()).id;
    const assignment = pick('client-' + clientId);
    await expect(assignment).toBeChecked();
    const shared = waitFor(target + '/access', 'PUT');
    await pick('save-access').click();
    expect((await shared).ok()).toBeTruthy();
    await pick('brand').click();
    await pick('brand-name').fill(brand);
    await pick('brand-color').fill('#0b6d72');
    const branded = waitFor(fleet + '/brand', 'PUT');
    await pick('brand-save').click();
    expect((await branded).ok()).toBeTruthy();
    expect((await snapshot()).brand).toMatchObject({ name: brand, color: '#0b6d72' });

    await signIn(client, email, password, brand);
    const own = client.getByTestId('fleet-site-' + studio);
    await expect(own).toBeVisible();
    await expect(client.getByTestId('fleet-site-' + journal)).toHaveCount(0);
    await own.click();
    await expect(client.getByTestId('fleet-details')).toHaveAttribute('data-site', studio);
    for (const testId of [
      'create',
      'tab-access',
      'tab-updates',
      'action-backup',
      'brand',
      'startup',
    ]) {
      await expect(client.getByTestId('fleet-' + testId)).toHaveCount(0);
    }
    expect(await client.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      390
    );
    await client.screenshot({ path: info.outputPath('client-sites.png'), fullPage: true });
    const customer = await apiHeaders(request, email, password);
    const visible = async () => {
      const response = await request.get(fleet, { headers: customer });
      expect(response.ok()).toBeTruthy();
      return response.json();
    };
    const allowed = await visible();
    expect(allowed.manage).toBe(false);
    expect(allowed.sites.map((s: { id: string }) => s.id)).toEqual([studio]);
    expect(JSON.stringify(allowed)).not.toContain(journal);
    expect(
      (
        await request.post(target + '/actions', { headers: customer, data: { action: 'backup' } })
      ).status()
    ).toBe(403);
    expect(
      (
        await request.put(target + '/access', { headers: customer, data: { client_ids: [] } })
      ).status()
    ).toBe(403);
    await pick('site-' + studio).click();
    await pick('tab-access').click();
    await expect(assignment).toBeChecked();
    await assignment.uncheck();
    const revoked = waitFor(target + '/access', 'PUT');
    await pick('save-access').click();
    expect((await revoked).ok()).toBeTruthy();
    expect((await visible()).sites).toEqual([]);
    const updated = client.waitForResponse(
      (r) => r.url() === fleet && r.request().method() === 'GET'
    );
    await client.reload();
    expect((await updated).ok()).toBeTruthy();
    await expect(own).toHaveCount(0);
    await expect(client.getByTestId('fleet-details')).toHaveCount(0);
  } finally {
    await client.close();
    expect(
      (await request.put(fleet + '/brand', { headers, data: before.brand })).ok()
    ).toBeTruthy();
  }
});
