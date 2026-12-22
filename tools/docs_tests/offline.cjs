/* eslint-env browser, node */
/* eslint-disable @typescript-eslint/no-var-requires */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');

const { chromium } = require('@playwright/test');

const { published, pages, locales } = require('../../docs/manual.json');

async function check() {
  const base = path.resolve(process.argv[2] || 'dist/docs');
  const address = (file) => pathToFileURL(path.join(base, file)).href;
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage({ offline: true });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('request', (request) => {
      if (!request.url().startsWith('file:')) errors.push(request.url());
    });
    await page.goto(address('index.html'));
    // Hold both scripts back to simulate slow loading from an extracted archive.
    const source = fs.readFileSync(path.join(base, 'ru/index.html'), 'utf8');
    await page.setContent(
      source
        .replace('<head>', '<head><base href="ru/">')
        .replaceAll('<script src=', '<script data-src=')
    );
    const input = page.locator('#q');
    assert.ok(await input.isDisabled());
    await page.addScriptTag({ url: address('ru/search.js') });
    assert.ok(await input.isDisabled());
    await page.addScriptTag({ url: address('manual.js') });
    assert.ok(await input.isEnabled());
    await input.fill('no-topic-with-this-name');
    assert.ok(await page.locator('#empty').isVisible());
    await page.goto(address('index.html'));
    await page.locator('a[lang=ru]').click();
    await page.waitForURL('**/ru/index.html');
    await input.fill('/api/admin/activity');
    assert.equal(
      await page.locator('#topics a:visible').first().getAttribute('data-page'),
      'routes'
    );
    await input.press('Enter');
    await page.waitForURL('**/ru/routes.html');
    await page.locator('header a[lang=en]').click();
    await page.waitForURL('**/en/routes.html');
    for (const lang of published) {
      for (const slug of pages) {
        const filename = lang + '/' + (slug === 'README' ? 'index' : slug) + '.html';
        await page.goto(address(filename));
        assert.equal(await page.locator('html').getAttribute('lang'), lang);
        assert.equal(await page.locator('html').getAttribute('dir'), locales[lang][1]);
        const links = await page
          .locator('a')
          .evaluateAll((nodes) => nodes.map((node) => node.href));
        for (const href of links.filter((url) => url.startsWith('file:'))) {
          const file = fileURLToPath(href);
          if (!file.startsWith(base + path.sep) || !fs.existsSync(file))
            errors.push(filename + ' → ' + href);
        }
        for (const width of [1280, 390]) {
          await page.setViewportSize({ width, height: 844 });
          if (
            await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)
          ) {
            errors.push(filename + ' overflow at ' + width);
          }
        }
      }
    }
    assert.deepEqual(errors, []);
    console.log(
      'Offline manual passed on desktop and mobile, ' +
        published.length * pages.length +
        ' chapters.'
    );
  } finally {
    await browser.close();
  }
}

check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
