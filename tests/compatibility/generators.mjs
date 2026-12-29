// Run after building create-cms-theme. All installs happen outside the monorepo.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { chromium, expect } from '@playwright/test';
import { freePort, running, withApi } from './starter-api.mjs';

const live = process.argv.includes('--live');
const versions = JSON.parse(readFileSync('package.json', 'utf8')).pnpm.overrides;
const work = mkdtempSync(join(tmpdir(), 'mdhaps-generator-'));
const screenshots = process.env.MDHAPS_TEST_SCREENSHOTS;
const env = { ...process.env, NEXT_TELEMETRY_DISABLED: '1' };
for (const key of [
  'MDHAPS_TOKEN',
  'MDHAPS_API_URL',
  'NEXT_PUBLIC_API_URL',
  'MDHAPS_SITE_URL',
  'NODE_ENV',
])
  delete env[key];
const node = process.execPath;
const read = (file) => JSON.parse(readFileSync(file, 'utf8'));
const opts = (cwd) => ({ cwd, env, stdio: 'inherit' });
function pnpm(cwd, ...args) {
  if (process.platform === 'win32')
    execFileSync('cmd.exe', ['/d', '/c', 'pnpm', ...args], opts(cwd));
  else execFileSync('pnpm', args, opts(cwd));
}
function install(cwd) {
  pnpm(
    cwd,
    'install',
    '--ignore-workspace',
    '--no-frozen-lockfile',
    process.env.MDHAPS_TEST_OFFLINE ? '--offline' : '--prefer-offline'
  );
}

async function checkSite(browser, cwd, starter, route, apiUrl, api, sitePort) {
  const fixture = read(join(cwd, 'starter.json'));
  const port = sitePort || (await freePort());
  const site = 'http://127.0.0.1:' + port;
  const options = {
    ...opts(cwd),
    env: { ...env, MDHAPS_SITE_URL: site, MDHAPS_API_URL: apiUrl || '' },
  };
  await running(
    node,
    ['node_modules/next/dist/bin/next', 'start', '-H', '127.0.0.1', '-p', port],
    options,
    site + '/en',
    async () => {
      if (api) {
        const theme = read(join(cwd, 'theme.json'));
        const active = await api('/themes/active', 'PUT', { name: theme.name });
        assert.equal(active.active, theme.name);
      }
      const page = await browser.newPage({ viewport: { width: 1440, height: 940 } });
      const errors = [];
      page.on('pageerror', (error) => errors.push(error.message));
      const visit = async (path, status = 200) => {
        const response = await page.goto(site + path);
        assert.equal(response.status(), status, path);
      };
      const id = (name) => page.getByTestId(name);
      const fits = async () =>
        assert.ok(
          await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
          'Horizontal overflow on ' + page.url()
        );
      const shot = async (label) => {
        if (screenshots)
          await page.screenshot({ path: join(screenshots, starter + '-' + label + '.png') });
      };
      try {
        await visit('/en');
        const home = fixture.pages.find((item) => item.slug === 'home');
        await expect(id('title')).toHaveText(home.en.title);
        await expect(page.locator('link[rel="alternate"][hreflang]')).toHaveCount(11);
        await expect(page.locator('meta[name="description"]')).toHaveAttribute(
          'content',
          home.en.description
        );
        await expect(page.locator('meta[property="og:title"]')).toHaveAttribute(
          'content',
          await page.title()
        );
        await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', site + '/en');
        await id('language').selectOption('ru');
        await expect(id('title')).toHaveText(home.ru.title);
        await expect(page.locator('html')).toHaveAttribute('lang', 'ru');
        await fits();
        await shot('desktop');
        await page.setViewportSize({ width: 360, height: 800 });
        for (const locale of fixture.locales) {
          await visit('/' + locale);
          await expect(page.locator('html')).toHaveAttribute('lang', locale);
          if (locale === 'ar') await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
          await fits();
        }
        await visit('/ru');
        await shot('mobile');
        await id('collection').click();
        const sample = fixture.items[0];
        await id('record-' + sample.slug).click();
        await expect(id('title')).toHaveText(sample.ru.title);
        await fits();
        await visit('/ru/' + route + '/missing-record', 404);
        await visit('/en/unknown-page', 404);
        assert.deepEqual(errors, []);
        if (!api) return;
        const fresh = {
          slug: 'published-today',
          status: 'published',
          fields: { ...sample.en, title: 'Published today' },
        };
        await api('/content/' + fixture.type, 'POST', fresh);
        await visit('/en/' + route);
        await id('record-' + fresh.slug).click();
        await expect(id('title')).toHaveText(fresh.fields.title);
        await expect(page.locator('link[rel="canonical"]')).toHaveAttribute(
          'href',
          site + '/en/' + route + '/' + fresh.slug
        );
        await visit('/ru/' + route + '/' + fresh.slug);
        await expect(page.locator('link[rel="canonical"]')).toHaveAttribute(
          'href',
          site + '/en/' + route + '/' + fresh.slug
        );
        await expect(page.locator('link[hreflang="ru"]')).toHaveCount(0);
        if (starter === 'journal') await id('contact').click();
        await id('name').fill('Site author');
        await id('email').fill('reader@example.org');
        await id('message').fill('Please send details about the new publication.');
        await id('consent').check();
        await id('submit').click();
        await expect(id('sent')).toBeVisible({ timeout: 10000 });
        assert.equal((await api('/leads')).total, 1);
        assert.deepEqual(errors, []);
      } finally {
        await page.close();
      }
    }
  );
}

async function connected(browser, cwd, starter, route, sitePort, apiUrl, api, token) {
  const run = (command) =>
    spawnSync(node, ['tools/starter.mjs', command], {
      cwd,
      encoding: 'utf8',
      env: { ...env, MDHAPS_API_URL: apiUrl, MDHAPS_TOKEN: token },
    });
  const command = (action) => {
    const result = run(action);
    assert.equal(result.status, 0, result.stderr + ' ' + result.stdout);
    console.log(result.stdout.trim().slice(-320));
  };
  const file = join(cwd, 'theme.json');
  const theme = read(file);
  const snapshot = () =>
    Promise.all(['/themes', '/content-types', '/forms', '/i18n/locales'].map((path) => api(path)));
  const before = await snapshot();
  for (const bad of [
    { cms: '>=99.0.0' },
    { cms: '<2.0.0' },
    { api: '^1.8.0' },
    { capabilities: ['futureFeature'] },
  ]) {
    writeFileSync(file, JSON.stringify({ ...theme, requires: { ...theme.requires, ...bad } }));
    const result = run('apply');
    assert.equal(result.status, 1);
    assert.match(result.stderr, /409|extension_incompatible/);
    await api('/themes/active', 'PUT', { name: theme.name }, 409);
    assert.deepEqual(await snapshot(), before);
    assert.ok(!existsSync(join(cwd, '.mdhaps-starter.json')));
  }
  writeFileSync(file, JSON.stringify(theme, null, 2) + '\n');
  command('check');
  assert.deepEqual(await snapshot(), before);
  command('apply');
  await checkSite(browser, cwd, starter, route, apiUrl, api, sitePort);
  const fixture = read(join(cwd, 'starter.json'));
  const endpoint = '/content/' + fixture.type + '/';
  command('remove');
  await api(endpoint + fixture.items[0].slug, 'GET', undefined, 404);
  assert.equal((await api(endpoint + 'published-today')).fields.title, 'Published today');
  assert.equal((await api('/leads')).total, 1);
}

let browser;
try {
  const tool = join(work, 'generator');
  mkdirSync(tool);
  const pack = resolve('packages/create-cms-theme');
  const archive = 'create-cms-theme-' + read(join(pack, 'package.json')).version + '.tgz';
  pnpm(pack, 'pack', '--pack-destination', tool.replaceAll('\\', '/'));
  writeFileSync(
    join(tool, 'package.json'),
    JSON.stringify({
      name: 'starter-test',
      private: true,
      packageManager: 'pnpm@8.15.0',
      dependencies: { 'create-cms-theme': 'file:./' + archive },
    })
  );
  install(tool);
  const cli = join(tool, 'node_modules/create-cms-theme/dist/index.js');
  if (process.env.MDHAPS_TEST_STARTER)
    assert.ok(['agency', 'journal', 'catalog'].includes(process.env.MDHAPS_TEST_STARTER));
  browser = await chromium.launch();
  for (const [starter, route, ...flags] of [
    ['agency', 'services'],
    ['journal', 'articles', '--javascript', '--no-tailwind'],
    ['catalog', 'products', '--no-tailwind'],
  ]) {
    if (process.env.MDHAPS_TEST_STARTER && process.env.MDHAPS_TEST_STARTER !== starter) continue;
    const base = join(work, starter);
    const themes = join(base, 'themes');
    mkdirSync(themes, { recursive: true });
    const name = 'site-' + starter;
    execFileSync(node, [cli, '--defaults', name, '--starter', starter, ...flags], opts(themes));
    const cwd = join(themes, name);
    assert.deepEqual(read(join(cwd, 'package.json')).dependencies, versions);
    install(cwd);
    pnpm(cwd, 'lint');
    pnpm(cwd, 'build');
    await checkSite(browser, cwd, starter, route);
    if (live) {
      const sitePort = await freePort();
      await withApi(base, themes, sitePort, (...args) =>
        connected(browser, cwd, starter, route, sitePort, ...args)
      );
    }
    console.log('PASS', starter, live ? 'offline + live' : 'offline');
  }
} finally {
  await browser?.close();
  rmSync(work, { recursive: true, force: true, maxRetries: 5 });
}
