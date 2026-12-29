import { expect, test, type Page } from '@playwright/test';
import { rolloutLabels } from '../../core/admin/components/fleet/rolloutLabels';
import type { Rollout, Site } from '../../core/admin/components/fleet/types';
import { ADMIN_URL } from './env';
import { browserResponseHeaders as headers } from './helpers';

const base = '/api/fleet';
const jobs = base + '/rollouts';
const now = '2026-02-01T01:00:00Z';
const brand = { name: 'Example', color: '#208877', logo_url: null };

function site(i: number): Site {
  const id = 'project-' + i;
  return {
    id,
    name: 'Site ' + i,
    domain: id + '.example.org',
    database: i % 2 ? 'sqlite' : 'postgresql',
    template: i % 2 ? 'default' : 'studio',
    provisioned: true,
    status: 'ready',
    busy: null,
    operations: ['check', 'domain', 'backup', 'restore_check', 'probe', 'update_cms'],
    probe_status: 'stale',
    probed_at: now,
    recovery: null,
    reconciliation_required: false,
    reconciliation_revision: 0,
    cms_version: '1.4.0',
    theme_version: '1.0.0',
    plugins_version: null,
    backups: 1,
    last_backup_at: now,
    certificate_status: 'valid',
    certificate_expires_at: null,
    checked_at: now,
    restart_required: false,
    admin_url: null,
    url: null,
  };
}

function rollout(ids: string[]): Rollout {
  return {
    id: 'a'.repeat(32),
    revision: 1,
    created_at: now,
    updated_at: now,
    status: 'running',
    wave: 1,
    sites: ids.map((id, index) => ({
      id,
      state: index ? 'pending' : 'running',
      before: '1.4.0',
      after: null,
      error: null,
    })),
  };
}

// Browser tests do not perform any actual installation writes. Fleet API tests exercise the worker.
async function dashboard(
  page: Page,
  sites: Site[],
  options: { plan?: Rollout; client?: boolean; locale?: string } = {}
) {
  const manage = !options.client;
  const locale = options.locale || 'en';
  const fixture = {
    plan: options.plan,
    stale: false,
    writes: [] as [string, unknown][],
    reads: [] as string[],
  };
  await page.route('**/api/**', (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname;
    const send = (json: unknown, status = 200) => route.fulfill({ status, headers, json });
    expect(req.headers()['x-mdhaps-session']).toBe('1');
    if (req.method() === 'GET') {
      fixture.reads.push(path);
      if (path === '/api/auth/me')
        return send({
          id: 'session',
          email: 'operator@example.org',
          username: 'Example',
          role: manage ? 'admin' : 'fleet_client',
          permissions: manage ? ['users:manage', 'settings:manage'] : [],
          fleet: { manage, brand },
        });
      if (path === '/api/auth/session/appearance')
        return send({ profile_key: 'session', accent_color: null, theme: 'light', locale });
      if (path === '/api/geo/locale') return send({ locale });
      if (path === base)
        return send({ enabled: true, manage, brand, sites, clients: [], templates: [] });
      if (path === jobs) return send(fixture.plan ? [fixture.plan] : []);
      if (path.endsWith('/backups')) return send([]);
      return send({});
    }
    const body = req.postDataJSON();
    fixture.writes.push([path, body]);
    if (path === jobs) {
      fixture.plan = rollout(body.site_ids);
      return send(fixture.plan, 202);
    }
    if (fixture.plan && path.startsWith(jobs + '/')) {
      if (fixture.stale) {
        fixture.plan.revision++;
        fixture.stale = false;
      }
      if (body.revision !== fixture.plan.revision)
        return send({ detail: { code: 'stale_revision' } }, 409);
      fixture.plan = {
        ...fixture.plan,
        revision: fixture.plan.revision + 1,
        status: path.endsWith('/cancel') ? 'cancelled' : 'running',
      };
      return send(fixture.plan);
    }
    if (path === base + '/sites/' + sites[0].id + '/reconcile') {
      sites[0].reconciliation_required = false;
      return send(sites[0]);
    }
    if (path === base + '/sites/' + sites[0].id + '/actions') {
      if (body.action === 'probe') sites[0].probe_status = 'ready';
      if (body.action === 'restore_check')
        sites[0].recovery = {
          checked_at: now,
          duration_ms: 1750,
          rpo_seconds: 42,
          mode: 'external',
          checks: [
            'database',
            'media',
            'config',
            'imports',
            'search',
            'login',
            'publish',
            'submission',
          ],
        };
      return send(sites[0]);
    }
    return send({}, 404);
  });
  await page.goto(ADMIN_URL + '/sites');
  await expect(page.getByTestId('fleet-panel')).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('lang', locale);
  return { fixture, pick: (id: string) => page.getByTestId('fleet-' + id) };
}

test('agency update controls have equivalent labels in ten locales', () => {
  expect(Object.keys(rolloutLabels).sort()).toEqual([
    'ar',
    'de',
    'en',
    'es',
    'fr',
    'hi',
    'ja',
    'pt',
    'ru',
    'zh',
  ]);
  for (const dictionary of Object.values(rolloutLabels)) {
    expect(Object.keys(dictionary).sort()).toEqual(Object.keys(rolloutLabels.en).sort());
    expect(Object.values(dictionary).every((value) => !!value.trim())).toBeTruthy();
  }
});

test('the first failure leaves all nine sites queued, with no automatic retries', async ({
  page,
}, info) => {
  const sites = Array.from({ length: 11 }, (_, i) => site(i));
  const { fixture, pick } = await dashboard(page, sites, { locale: 'ru' });
  await pick('rollouts').click();
  const order = sites.slice(0, 10).map((s) => s.id);
  for (const id of order) await pick('select-' + id).check();
  await expect(pick('select-project-10')).toBeDisabled();
  await pick('moveUp-project-1').click();
  [order[0], order[1]] = [order[1], order[0]];
  await expect(pick('order').getByRole('listitem').first()).toContainText(order[0]);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: info.outputPath('order.png'), fullPage: true });
  page.once('dialog', (dialog) => dialog.dismiss());
  await pick('rollout-start').click();
  expect(fixture.writes).toEqual([]);
  page.once('dialog', (dialog) => dialog.accept());
  await pick('rollout-start').click();
  await expect(pick('rollout-log')).toHaveAttribute('data-status', 'running');
  expect(fixture.writes).toEqual([[jobs, { site_ids: order, confirm: true }]]);
  const plan = fixture.plan!;
  plan.status = 'failed';
  plan.revision++;
  plan.sites[0].state = 'failed';
  plan.sites[0].error = 'backup_invalid';
  await expect(pick('result-' + order[0])).toContainText(rolloutLabels.ru.backup_invalid);
  await expect(pick('rollout-log').locator('[data-state=pending]')).toHaveCount(9);
  await expect(pick('advance')).toHaveCount(0);
  await expect(pick('cancel')).toHaveCount(0);
  await page.reload();
  await pick('rollouts').click();
  await expect(pick('rollout-log')).toHaveAttribute('data-status', 'failed');
  expect(fixture.writes).toHaveLength(1);
});

test('an operator must approve each wave and each restart against the latest revision', async ({
  page,
}) => {
  const sites = Array.from({ length: 10 }, (_, i) => site(i));
  const plan = rollout(sites.map((s) => s.id));
  plan.status = 'waiting';
  plan.sites[0].state = 'updated';
  plan.sites[0].after = '1.5.0';
  const { fixture, pick } = await dashboard(page, sites, { plan });
  await pick('rollouts').click();
  await expect(pick('advance')).toContainText(rolloutLabels.en.advance);
  page.once('dialog', (dialog) => dialog.accept());
  await pick('advance').click();
  await expect(pick('rollout-log')).toHaveAttribute('data-status', 'running');
  expect(fixture.writes).toEqual([
    [jobs + '/' + plan.id + '/advance', { revision: 1, confirm: true }],
  ]);
  const next = fixture.plan!;
  next.revision = 5;
  next.wave = 2;
  next.status = 'restart';
  next.sites[1].state = 'restart';
  await expect(pick('advance')).toContainText(rolloutLabels.en.resume);
  expect(fixture.writes).toHaveLength(1);
  // Simulate another operator changing the revision after the last read.
  fixture.stale = true;
  page.once('dialog', (dialog) => dialog.accept());
  await pick('advance').click();
  await expect(pick('panel').getByRole('alert')).toContainText(rolloutLabels.en.stale_revision);
  expect(fixture.writes[1]).toEqual([
    jobs + '/' + plan.id + '/advance',
    { revision: 5, confirm: true },
  ]);
  page.once('dialog', (dialog) => dialog.accept());
  await expect(pick('rollout-log')).toHaveAttribute('data-revision', '6');
  await pick('cancel').click();
  await expect(pick('rollout-log')).toHaveAttribute('data-status', 'cancelled');
  expect(fixture.writes[2]).toEqual([
    jobs + '/' + plan.id + '/cancel',
    { revision: 6, confirm: true },
  ]);
});

test('new submissions block updates until explicit reconciliation and diagnostics show measured results', async ({
  page,
}, info) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const project = site(0);
  project.reconciliation_required = true;
  project.reconciliation_revision = 7;
  const { fixture, pick } = await dashboard(page, [project], { locale: 'ar' });
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await pick('rollouts').click();
  await expect(pick('select-project-0')).toBeDisabled();
  await expect(pick('reconciliation')).toContainText(rolloutLabels.ar.reconcileHint);
  await pick('tab-updates').click();
  await expect(pick('action-update_cms')).toBeDisabled();
  page.once('dialog', (dialog) => dialog.dismiss());
  await pick('reconcile').click();
  expect(fixture.writes).toEqual([]);
  page.once('dialog', (dialog) => dialog.accept());
  await pick('reconcile').click();
  await expect(pick('reconciliation')).toHaveCount(0);
  expect(fixture.writes).toEqual([
    [base + '/sites/project-0/reconcile', { revision: 7, confirm: true }],
  ]);
  await expect(pick('action-update_cms')).toBeEnabled();
  await expect(pick('action-update_theme')).toBeDisabled();
  await pick('tab-overview').click();
  await expect(pick('probe')).toContainText(rolloutLabels.ar.stale);
  await pick('action-probe').click();
  await expect(pick('probe')).toContainText(rolloutLabels.ar.passed);
  await pick('tab-backups').click();
  await pick('action-restore_check').click();
  await expect(pick('recovery')).toContainText(rolloutLabels.ar.external);
  await expect(pick('recovery').getByRole('listitem')).toHaveCount(8);
  await expect(pick('recovery')).toContainText(new Intl.NumberFormat('ar').format(1.75));
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: info.outputPath('recovery.png'), fullPage: true });
});

test('clients cannot view the rollout log or invoke checks', async ({ page }) => {
  const { fixture, pick } = await dashboard(page, [site(3)], { client: true });
  await expect(pick('site-project-3')).toBeVisible();
  for (const id of [
    'rollouts',
    'operations',
    'reconcile',
    'action-probe',
    'recovery',
    'tab-updates',
    'tab-backups',
  ]) {
    await expect(pick(id)).toHaveCount(0);
  }
  expect(fixture.reads).not.toContain(jobs);
  expect(fixture.writes).toEqual([]);
});
