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
    await page.locator('summary').click();
    await page.locator('header a[lang=en]').click();
    await page.waitForURL('**/en/routes.html');
    const queries = {
      en: 'translation',
      ru: 'перевод',
      ar: 'التَّرْجَمَة',
      de: 'Übersetzung',
      es: 'traduccion',
      fr: 'traduction',
      hi: 'अनुवाद',
      ja: '翻訳',
      pt: 'traducao',
      zh: '翻译',
    };
    for (const width of [1280, 360]) {
      await page.setViewportSize({ width, height: 844 });
      await page.goto(address('index.html'));
      assert.deepEqual(
        await page.locator('nav a').evaluateAll((nodes) => nodes.map((a) => a.lang)),
        published
      );
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await page.locator('nav a[lang=en]').click();
      for (const lang of published) {
        const summary = page.locator('summary');
        await summary.focus();
        await summary.press('Enter');
        const option = page.locator(`header a[lang="${lang}"]`);
        assert.ok(await option.isVisible());
        await option.press('Escape');
        assert.ok(await summary.evaluate((node) => document.activeElement === node));
        await summary.click();
        await option.click();
        await page.waitForURL(`**/${lang}/index.html`);
        assert.equal(await summary.textContent(), locales[lang][0]);
        await input.fill(queries[lang] || 'API');
        assert.ok(await page.locator('#topics a[data-page="translations"]').isVisible(), lang);
        await input.fill('no-such-chapter-918');
        assert.ok(await page.locator('#empty').isVisible());
        await input.fill('/api/admin/activity');
        await input.press('Enter');
        await page.waitForURL(`**/${lang}/routes.html`);
        assert.equal(
          await page
            .locator('code')
            .first()
            .evaluate((node) => getComputedStyle(node).direction),
          'ltr'
        );
        await page.locator('header .brand').click();
        await page.waitForURL(`**/${lang}/index.html`);
      }
    }
    for (const lang of published) {
      for (const slug of pages) {
        const filename = lang + '/' + (slug === 'README' ? 'index' : slug) + '.html';
        await page.goto(address(filename));
        assert.equal(await page.locator('html').getAttribute('lang'), lang);
        assert.equal(await page.locator('html').getAttribute('dir'), locales[lang][1]);
        const menuLinks = await page
          .locator('header nav a')
          .evaluateAll((nodes) =>
            nodes.map((a) => [
              a.lang,
              a.hreflang,
              a.dir,
              a.getAttribute('href'),
              a.getAttribute('aria-current'),
            ])
          );
        assert.deepEqual(
          menuLinks,
          published.map((target) => [
            target,
            target,
            locales[target][1],
            '../' + target + '/' + path.basename(filename),
            target === lang ? 'page' : null,
          ]),
          filename
        );
        const links = await page
          .locator('a')
          .evaluateAll((nodes) => nodes.map((node) => node.href));
        for (const href of links.filter((url) => url.startsWith('file:'))) {
          const file = fileURLToPath(href);
          if (!file.startsWith(base + path.sep) || !fs.existsSync(file))
            errors.push(filename + ' → ' + href);
        }
        for (const width of [1280, 390, 320]) {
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
