import { readFileSync } from 'node:fs';
import { test, expect, type Page } from '@playwright/test';

import { wordpressLabels } from '../../core/admin/components/transfer/wordpressLabels';
import type { WordPressJob } from '../../core/admin/components/transfer/wordpress';
import { test as appearanceTest } from './appearance';
import { ADMIN_URL } from './env';
import { browserResponseHeaders as headers, login } from './helpers';

const site = 'https://migration.example.org/blog';
const id = 'a'.repeat(32);
const expired = 'e'.repeat(32);
const renewed = 'b'.repeat(32);
const jobs = '/api/transfer/wordpress/jobs';
const path = jobs + '/' + id;
const date = '2026-02-01T01:00:00Z';
const source = site + '/' + 'long-slug-'.repeat(30);

function initial(): WordPressJob {
  return {
    id,
    site,
    wp_type: 'both',
    batch_size: 23,
    media: true,
    status: 'running',
    phase: 'inventory',
    generation: 1,
    processed: 23,
    total: 10500,
    requests: 3,
    batches: 1,
    proof_valid: true,
    counts: { planned: 23 },
    created_at: date,
    updated_at: date,
  };
}
const item = {
  kind: 'post',
  wp_id: 7,
  state: 'planned',
  reason: '',
  source_url: source,
  target_url: '/blog/article',
  content_id: '',
  version: 0,
};
function transfer(page: Page) {
  return (key: string) => page.getByTestId('transfer-' + key);
}
function jobTool(page: Page) {
  return (key: string) => page.getByTestId('wp-' + key);
}

test('the batch operator has the same labels in all ten languages', () => {
  expect(Object.keys(wordpressLabels).sort()).toEqual([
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
  for (const dictionary of Object.values(wordpressLabels)) {
    expect(Object.keys(dictionary).sort()).toEqual(Object.keys(wordpressLabels.en).sort());
    expect(Object.values(dictionary).every((value) => !!value.trim())).toBeTruthy();
  }
});

test('a verified WordPress transfer survives navigation, re-verifies before resume and requires draft approval', async ({
  page,
}) => {
  test.setTimeout(100000);
  const wp = jobTool(page),
    field = transfer(page);
  let current = initial();
  let challenge = '';
  const writes: string[] = [];
  const outside: string[] = [];
  await page.route(site + '/**', (route) => {
    outside.push(route.request().url());
    return route.abort();
  });
  await page.route('**/api/transfer/**', (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const endpoint = url.pathname;
    const reply = (json: unknown, status = 200) => route.fulfill({ headers, status, json });
    expect(req.headers()['x-mdhaps-session']).toBe('1');
    if (req.method() === 'GET') {
      if (endpoint === jobs) return reply({ jobs: [{ ...current, proof_method: 'wordpress' }] });
      if (endpoint === path) return reply({ ...current, proof_method: 'wordpress' });
      if (endpoint === path + '/report')
        return reply({ counts: { planned: 1 }, total: 1, items: [item] });
    }
    writes.push(req.method() + ' ' + endpoint);
    if (endpoint === '/api/transfer/domain/challenge') {
      const method = challenge ? 'wordpress' : 'dns';
      expect(req.postDataJSON()).toEqual({ site, method, rights: true });
      challenge = challenge === expired ? renewed : challenge ? expired : id;
      return reply({
        id: challenge,
        site,
        method,
        target: '_mdhaps.migration.example.org',
        value: 'mdhaps-site-verification=' + 'c'.repeat(43),
        expires_in: 900,
      });
    }
    if (endpoint === '/api/transfer/domain/' + challenge + '/verify')
      return reply({ detected: 'wordpress', feed_path: null, expires_in: 900 });
    if (endpoint === jobs) {
      expect(req.postDataJSON()).toEqual({
        stage_id: id,
        media: true,
        batch_size: 23,
        wp_type: 'both',
        confirm: true,
      });
      return reply(current, 202);
    }
    if (endpoint === path + '/pause') {
      current = {
        ...current,
        generation: 2,
        status: 'paused',
        proof_valid: false,
        error: 'proof_expired',
      };
      return reply(current);
    }
    if (endpoint === path + '/resume') {
      expect(req.postDataJSON()).toEqual({
        stage_id: challenge,
        expected_generation: 2,
        expected_phase: 'inventory',
      });
      if (challenge === expired) return reply({ detail: 'proof_expired' }, 410);
      expect(challenge).toBe(renewed);
      current = {
        ...current,
        status: 'ready',
        proof_valid: true,
        error: '',
        processed: 10500,
        counts: { planned: 10500 },
      };
      return reply(current);
    }
    if (endpoint === path + '/apply') {
      expect(req.postDataJSON()).toEqual({ confirm: true });
      current = { ...current, status: 'completed', phase: 'apply', counts: { created: 10500 } };
      return reply(current);
    }
    throw new Error('Unexpected call ' + req.method() + ' ' + endpoint);
  });
  await login(page);
  await page.setViewportSize({ width: 360, height: 840 });
  await page.goto(ADMIN_URL + '/transfer');
  await field('site').fill(site);
  await field('rights').check();
  await field('challenge').click();
  await expect(field('use-batches')).toHaveCount(0);
  await field('verify').click();
  await field('use-batches').click();
  await expect(wp('media')).not.toBeChecked();
  await wp('media').check();
  await wp('batch-size').fill('51');
  await wp('start').click();
  expect(writes).toHaveLength(2);
  await wp('batch-size').fill('23');
  await wp('start').click();
  await expect(wp('progress')).toContainText('23');
  await expect(wp('row')).toContainText(source);
  await expect(wp('apply')).toHaveCount(0);
  expect(await page.locator('html').evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(360);
  await wp('pause').click();
  await expect(wp('resume')).toBeVisible();
  await page.reload();
  await field('batches-mode').click();
  await wp('job').click();
  await wp('resume').click();
  await expect(field('site')).toHaveValue(site);
  await expect(field('site')).not.toBeEditable();
  await expect(field('challenge')).toBeDisabled();
  await field('rights').check();
  await field('challenge').click();
  await expect(field('method')).toHaveCount(0);
  await expect(wp('owner-settings')).toHaveAttribute(
    'href',
    site + '/wp-admin/options-general.php?page=mdhaps-ownership'
  );
  await expect(wp('owner-settings')).toHaveAttribute('referrerpolicy', 'no-referrer');
  await expect(field('verify')).toContainText(wordpressLabels.en.resume);
  await field('verify').click();
  // The proof expired after verification, before /resume accepted it.
  // The operator must be able to obtain a new code without leaving this job.
  await expect(field('challenge')).toBeDisabled();
  await expect(field('rights')).not.toBeChecked();
  await expect(field('verify')).toHaveCount(0);
  await expect(field('method')).toHaveValue('wordpress');
  await field('rights').check();
  await field('challenge').click();
  await field('verify').click();
  await wp('apply').click();
  expect(writes.some((w) => w.endsWith('/apply'))).toBeFalsy();
  await wp('confirm').click();
  await expect(wp('status')).toHaveText(wordpressLabels.en.completed);
  await expect(wp('recheck')).toBeVisible();
  expect(outside).toEqual([]);
  expect(writes).toEqual([
    'POST /api/transfer/domain/challenge',
    'POST /api/transfer/domain/' + id + '/verify',
    'POST ' + jobs,
    'POST ' + path + '/pause',
    'POST /api/transfer/domain/challenge',
    'POST /api/transfer/domain/' + expired + '/verify',
    'POST ' + path + '/resume',
    'POST /api/transfer/domain/challenge',
    'POST /api/transfer/domain/' + renewed + '/verify',
    'POST ' + path + '/resume',
    'POST ' + path + '/apply',
  ]);
});

appearanceTest(
  'WordPress report filters, pagination, protected downloads, cancellation and recovery after a lost reply in RTL',
  async ({ page, preferences }) => {
    const wp = jobTool(page),
      field = transfer(page);
    let current: WordPressJob = {
      ...initial(),
      phase: 'apply',
      status: 'paused',
      error: 'source_changed',
    };
    const writes: string[] = [];
    const requests: string[] = [];
    await page.route('**/api/transfer/**', (route) => {
      const req = route.request();
      const url = new URL(req.url());
      const endpoint = url.pathname;
      const reply = (json: unknown) => route.fulfill({ headers, json });
      expect(req.headers()['x-mdhaps-session']).toBe('1');
      if (req.method() === 'GET') {
        if (endpoint === jobs) return reply({ jobs: [{ ...current, proof_method: 'wordpress' }] });
        if (endpoint === path) return reply({ ...current, proof_method: 'wordpress' });
        if (endpoint === path + '/report') {
          const params = url.searchParams;
          const group = params.get('kind'),
            state = params.get('state');
          const offset = Number(params.get('offset'));
          requests.push([group, state, offset].join('/'));
          expect(params.get('limit')).toBe('50');
          if (group === 'link') {
            return reply({
              counts: { cycle: 1, chain: 50 },
              total: state ? 1 : 51,
              items: [{ ...item, wp_id: offset + 1, kind: 'link', state: state || 'chain' }],
            });
          }
          return reply({
            counts: { conflict: 1 },
            total: 1,
            items: [{ ...item, state: 'conflict', reason: 'both_changed' }],
          });
        }
        if (
          [path + '/report.csv', path + '/redirects.csv', path + '/summary.json'].includes(endpoint)
        ) {
          return route.fulfill({
            headers,
            contentType: 'application/octet-stream',
            body: 'report ' + endpoint,
          });
        }
      }
      writes.push(req.method() + ' ' + endpoint);
      if (endpoint === path + '/recheck') {
        current = {
          ...current,
          phase: 'recheck',
          status: 'ready',
          error: '',
          counts: { conflict: 1 },
        };
        return route.abort('failed');
      }
      if (endpoint === path + '/cancel') {
        expect(req.postDataJSON()).toEqual({ confirm: true });
        current = { ...current, status: 'cancelled', counts: { untouched: 1, edited: 2 } };
        return reply(current);
      }
      throw new Error(endpoint);
    });
    await login(page);
    await page.setViewportSize({ width: 1440, height: 980 });
    await page.goto(ADMIN_URL + '/transfer');
    await field('batches-mode').click();
    await wp('job').click();
    await expect(wp('resume')).toHaveCount(0);
    await wp('recheck').click();
    await expect(
      page.getByRole('alert').filter({ hasText: wordpressLabels.en.reload })
    ).toBeVisible();
    await wp('history').click();
    await wp('job').click();
    await expect(wp('row')).toContainText(wordpressLabels.en.both_changed);
    await wp('kind').selectOption('link');
    await wp('report').getByRole('button', { name: 'Next', exact: true }).click();
    await expect(wp('row')).toContainText('#51');
    await wp('state').selectOption('cycle');
    await expect(wp('row')).toContainText(wordpressLabels.en.cycle);
    expect(requests).toContain('link/cycle/0');
    await page.getByRole('button', { name: 'Language' }).click();
    await page.getByRole('option', { name: 'العربية' }).click();
    await expect.poll(preferences).toMatchObject({ locale: 'ar' });
    await page.setViewportSize({ width: 360, height: 820 });
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await expect(wp('row')).toContainText(wordpressLabels.ar.cycle);
    await expect(wp('state')).toHaveValue('cycle');
    expect(await page.locator('html').evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(360);
    for (const filename of ['report.csv', 'redirects.csv', 'summary.json']) {
      const pending = page.waitForEvent('download');
      await wp('download-' + filename).click();
      const file = await pending;
      expect(readFileSync(await file.path(), 'utf8')).toBe('report ' + path + '/' + filename);
    }
    await wp('cancel').click();
    await wp('close').click();
    expect(writes).toEqual(['POST ' + path + '/recheck']);
    await wp('cancel').click();
    await wp('confirm').click();
    await expect(wp('status')).toHaveText(wordpressLabels.ar.cancelled);
    await expect(wp('batches')).toContainText(wordpressLabels.ar.untouched);
    await expect(wp('batches')).toContainText(wordpressLabels.ar.edited);
    await expect(wp('apply')).toHaveCount(0);
    expect(writes).toEqual(['POST ' + path + '/recheck', 'POST ' + path + '/cancel']);
  }
);
