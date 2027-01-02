const { chromium, expect } = require('@playwright/test');
const path = require('node:path');
const { locales, messages } = require('../../themes/studio/app/i18n.ts');
const translations = require('./translations.json');

async function check() {
  const browser = await chromium.launch({ executablePath: process.env.E2E_CHROMIUM || undefined });
  try {
    const page = await browser.newPage({
      baseURL: process.argv[2],
      viewport: { width: 1440, height: 960 },
    });
    const html = page.locator('html');
    const language = page.getByTestId('studio-language');
    const previewQuery = '?preview_token=' + encodeURIComponent(process.env.PREVIEW_TOKEN);
    const screenshot = async (name) => {
      if (process.env.STUDIO_SCREENSHOTS)
        await page.screenshot({
          path: path.join(process.env.STUDIO_SCREENSHOTS, name + '.png'),
          fullPage: true,
        });
    };
    // The isolated import uses a random API port and has no browser sessions.
    // Mock only the profile transport. Pages and translations use the real API.
    const prefs = { profile_key: '1'.repeat(64), theme: null, locale: null, accent_color: null };
    let dropWrites = 0;
    const writes = [];
    await page.route('**/api/auth/session/appearance', async (route) => {
      const request = route.request();
      if (request.method() === 'PATCH') {
        const payload = request.postDataJSON();
        writes.push(payload);
        if (dropWrites > 0) {
          dropWrites--;
          return route.abort();
        }
        for (const key of Object.keys(prefs)) {
          if (key in payload) prefs[key] = payload[key];
        }
      }
      await route.fulfill({
        headers: {
          'Access-Control-Allow-Origin': process.argv[2],
          'Access-Control-Allow-Credentials': 'true',
        },
        json: prefs,
      });
    });
    async function checkLanguage(code) {
      await expect(html).toHaveAttribute('lang', code);
      await expect(html).toHaveAttribute('dir', code === 'ar' ? 'rtl' : 'ltr');
      await expect(language).toHaveAccessibleName(messages[code].language);
      await expect(page.locator('mdhaps-accent')).toHaveAttribute('lang', code);
    }
    async function chooseLanguage(code) {
      await language.click();
      const menu = page.getByRole('listbox');
      await expect(menu.getByRole('option')).toHaveCount(10);
      await menu.locator(`[role="option"][lang="${code}"]`).click();
      await expect.poll(() => prefs.locale).toBe(code);
      await checkLanguage(code);
    }
    async function checkMobileWidth() {
      expect(await html.evaluate((root) => root.scrollWidth), page.url()).toBe(375);
    }
    async function checkSharedSections(preview) {
      const stats = page.locator('[data-block="stats"]');
      const grid = stats.locator('[data-visual-grid]');
      const steps = page.locator('[data-block="steps"]');
      await expect(grid.locator('dd')).toHaveText(['12', '42', '8']);
      await expect(steps.locator('h3')).toHaveText('Встреча');
      await expect(page.locator('[data-block="pricing"]')).toContainText('50 000 ₽');
      await expect(page.locator('[data-block="quote"] figcaption')).toHaveText('Нина');
      const question = page.locator('[data-block="faq"] summary');
      const answer = page.locator('[data-block="faq"] details p');
      await expect(question).toHaveText('Где встречаемся?');
      await expect(answer).toBeHidden();
      await question.press('Enter');
      await expect(answer).toBeVisible();
      await expect(answer).toHaveText('В студии или онлайн.');
      await question.click();
      await expect(answer).toBeHidden();

      // Phone inherits tablet padding but explicitly restores the steps.
      for (const [width, columns, gap, pad, radius, size] of [
        [768, 2, 20, 16, 24, 32],
        [375, 1, 12, 16, 8, 26],
        [1440, 3, 36, 28, 24, 40],
      ]) {
        await page.setViewportSize({ width, height: 960 });
        await expect(page.locator('h1:visible')).toHaveText(
          width === 768 ? 'Архитектурное бюро' : 'Дом у реки'
        );
        await expect(page.locator('[data-testid="studio-consultation"]:visible')).toHaveCount(
          preview ? 0 : 1
        );
        const viewServices = page.locator('.hero a[href^="#services"]:visible');
        if (width === 768) {
          await expect(viewServices).toHaveCount(0);
          await expect(page.locator('.catalog:visible')).toHaveCount(0);
        } else {
          const target = width === 375 ? '#services-2' : '#services';
          await expect(viewServices).toHaveAttribute('href', target);
          await expect(page.locator(target)).toBeVisible();
          expect(
            await page
              .locator(target + ' .card')
              .evaluateAll((cards) =>
                cards.every((card) => card.scrollWidth <= card.clientWidth + 1)
              )
          ).toBe(true);
        }
        await expect(stats).toHaveCSS('padding-inline-start', pad + 'px');
        await expect(stats).toHaveCSS('border-radius', radius + 'px');
        await expect(stats.locator('h2')).toHaveCSS('font-size', size + 'px');
        await expect(grid.locator('dd').first()).toHaveCSS('font-size', size + 'px');
        await expect(grid).toHaveCSS('column-gap', gap + 'px');
        expect(
          await grid.evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(' ').length)
        ).toBe(columns);
        await expect(steps).toBeVisible({ visible: width !== 768 });
        expect(await html.evaluate((root) => root.scrollWidth)).toBe(width);
      }
    }
    async function checkHeroDesign() {
      const hero = page.locator('.hero');
      await expect(hero.locator('[data-artwork="cabin"] svg')).toBeVisible();
      await expect(hero).toHaveCSS('padding-inline-start', '24px');
      await expect(hero).toHaveCSS('padding-block-start', '28px');
      await expect(hero).toHaveCSS('background-color', 'rgb(220, 235, 229)');
      await expect(hero.locator('p')).toHaveCSS('color', 'rgb(23, 60, 53)');
      await expect(hero.locator('p')).toHaveCSS('font-size', '18px');
      await expect(hero.locator('h1')).toHaveCSS('font-size', '44px');
      await expect(hero.locator('h1')).toHaveCSS('font-weight', '600');
      await expect(hero.locator('h1')).toHaveCSS('font-family', /^Georgia/);
      await expect(hero.locator('h1')).toHaveCSS('text-align', 'center');
    }

    if (process.argv.includes('--global-styles')) {
      await page.goto('/');
      const body = page.locator('body');
      const heading = page.locator('.hero h1');
      await expect(html).toHaveAttribute('data-project-accent', '#165ea5');
      await expect(html).toHaveCSS('--brand', '#165ea5');
      await expect(body).toHaveCSS('background-color', 'rgb(241, 244, 249)');
      await expect(body).toHaveCSS('color', 'rgb(16, 32, 48)');
      await expect(body).toHaveCSS('max-width', '1080px');
      await expect(body).toHaveCSS('font-family', /^Georgia/);
      await expect(page.locator('.hero p')).toHaveCSS('font-size', '17px');
      await expect(heading).toHaveCSS('font-family', /monospace/);
      await expect(heading).toHaveCSS('font-size', '38px');
      await expect(page.locator('.catalog')).toHaveCSS('border-radius', '12px');
      await expect(page.locator('.catalog [data-visual-grid]')).toHaveCSS('gap', '16px');
      // Explicit local styles take precedence over project-wide defaults.
      await page.goto('/ru/home');
      await checkHeroDesign();
      await expect(page.locator('[data-block="stats"]')).toHaveCSS('border-radius', '24px');
      await expect(page.locator('[data-block="stats"] [data-visual-grid]')).toHaveCSS(
        'gap',
        '36px'
      );
      Object.assign(prefs, { theme: 'dark', accent_color: '#2274ee' });
      await page.goto('/');
      await expect(html).toHaveClass(/dark/);
      await expect(html).toHaveCSS('--brand', '#2274ee');
      await expect(body).not.toHaveCSS('background-color', 'rgb(241, 244, 249)');
      await expect(body).not.toHaveCSS('color', 'rgb(16, 32, 48)');
      await expect(heading).toHaveCSS('font-size', '38px');
      return;
    }

    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Пространство для жизни' })).toBeVisible();
    await expect(page.locator('.card')).toHaveCount(3);
    await expect(page.locator('footer')).toContainText('Бюро «Форма»');
    await screenshot('studio');
    await page.getByRole('link', { name: /Загородный дом/ }).click();
    await expect(page.locator('h1')).toHaveText('Загородный дом');
    await page.getByRole('link', { name: /Вера Ланская/ }).click();
    await expect(page.locator('h1')).toHaveText('Вера Ланская');
    await page.goto('/home' + previewQuery);
    await expect(page.getByText('Предпросмотр')).toBeVisible();
    const runtime = await page.request.get('/api/theme-runtime');
    expect(await runtime.json()).toMatchObject({ theme: 'studio', locales });
    // The batched catalogue and a direct page must show the same localized
    // promise, even before React takes over or a visitor has a stored profile.
    const direct = await browser.newPage({ baseURL: process.argv[2], javaScriptEnabled: false });
    const weeks = {
      ru: 'от 12 недель',
      en: 'From 12 weeks',
      zh: '12周起',
      es: 'A partir de 12 semanas',
      fr: 'À partir de 12 semaines',
      de: 'Ab 12 Wochen',
      pt: 'A partir de 12 semanas',
      ja: '12週間から',
      ar: 'من 12 أسبوعًا',
      hi: 'कम से कम 12 सप्ताह',
    };
    for (const code of locales) {
      const href = '/services/house?lang=' + code;
      await direct.goto('/' + code + '/home');
      const card = direct.locator(`.card[href="${href}"]`);
      await expect(card.locator('.duration')).toHaveText(weeks[code]);
      await direct.goto(href);
      await expect(direct.locator('html')).toHaveAttribute('lang', code);
      await expect(direct.locator('html')).toHaveAttribute('dir', code === 'ar' ? 'rtl' : 'ltr');
      await expect(direct.locator('h1')).toHaveText(
        code === 'ru' ? 'Загородный дом' : translations[code].house.title
      );
      await expect(direct.locator('article small')).toHaveText(weeks[code]);
    }
    await direct.goto('/layout-test');
    await expect(direct.locator('h1:visible')).toHaveText('Дом');
    await expect(direct.locator('.hero h2:visible')).toHaveText('Сад');
    await expect(direct.locator('.hero a[href^="#services"]:visible')).toHaveCount(0);
    await direct.setViewportSize({ width: 375, height: 800 });
    await expect(direct.locator('h1:visible')).toHaveText('Сад');
    await expect(direct.locator('.hero h2:visible')).toHaveCount(0);
    // Grid geometry and disclosures also work before hydration or without JS.
    for (const code of ['en', 'ar', 'de', 'es', 'fr', 'hi', 'ja', 'pt', 'zh']) {
      await direct.goto('/' + code + '/grid-test');
      const quotes = direct.locator('blockquote p');
      await expect(quotes).toHaveText(['House', 'Light', 'Garden']);
      await expect(quotes.first()).toHaveCSS('color', 'rgb(255, 0, 0)');
      await expect(quotes.last()).toHaveCSS('color', 'rgb(0, 0, 255)');
    }
    const gridQuery = '?preview_token=' + encodeURIComponent(process.env.GRID_PREVIEW);
    for (const suffix of ['', gridQuery]) {
      await direct.goto('/en/grid-test' + suffix);
      await expect(direct.locator('h1')).toHaveText('Reviews');
      const grid = direct.locator('main > [data-block="container"] > [data-visual-layout]');
      const cells = grid.locator(':scope > [data-visual-cell]');
      await expect(cells).toHaveCount(3);
      const inner = cells.nth(1).locator('[data-visual-layout]');
      await expect(inner).toHaveCSS('row-gap', '8px');
      const quote = inner.locator('blockquote p');
      await expect(quote).toHaveText('Light');
      await expect(quote).toHaveCSS('color', 'rgb(23, 60, 53)');
      await inner.locator('summary').click();
      await expect(inner.locator('details p')).toHaveText('Tomorrow.');
      await expect(inner.locator('details p')).toBeVisible();
      for (const [width, columns, gap, alignment] of [
        [1280, 2, 24, 'center'],
        [768, 3, 18, 'start'],
        [375, 1, 12, 'stretch'],
      ]) {
        await direct.setViewportSize({ width, height: 900 });
        await expect(grid).toHaveCSS('align-items', alignment);
        await expect(grid).toHaveCSS('column-gap', gap + 'px');
        const tracks = await grid.evaluate((el) =>
          getComputedStyle(el).gridTemplateColumns.split(' ').map(parseFloat)
        );
        expect(tracks).toHaveLength(columns);
        const size = async (cell) => cell.evaluate((el) => el.getBoundingClientRect().width);
        const first = await size(cells.first());
        const second = await size(cells.nth(1));
        // Desktop uses unequal tracks, tablet uses a two-column span.
        expect(
          Math.abs(first - (columns === 1 ? second : 2 * second + (columns === 3 ? gap : 0)))
        ).toBeLessThan(1);
        if (columns === 1) {
          await expect(cells.last()).toBeHidden();
          await expect(quote).toHaveCSS('font-size', '19px');
        } else {
          expect(Math.abs((await size(cells.last())) - (await size(grid)))).toBeLessThan(1);
        }
        expect(await direct.locator('html').evaluate((el) => el.scrollWidth)).toBe(width);
      }
    }
    await direct.goto('/narrow-test');
    await direct.locator('summary').nth(1).click();
    for (const width of [320, 375, 768]) {
      await direct.setViewportSize({ width, height: 900 });
      const grids = direct.locator('[data-visual-layout]');
      await expect(grids).toHaveCount(3);
      expect(
        await grids.evaluateAll((items) =>
          items.map((node) => getComputedStyle(node).gridTemplateColumns.split(' ').length)
        )
      ).toEqual([4, 1, 4]);
      const overflow = await direct
        .locator('[data-visual-cell]')
        .evaluateAll((items) =>
          items
            .filter((node) => node.scrollWidth > node.clientWidth + 1)
            .map((node) => [
              node.firstElementChild.dataset.block,
              node.clientWidth,
              node.scrollWidth,
            ])
        );
      expect(overflow, 'Cell overflow at width ' + width).toEqual([]);
      expect(await direct.locator('html').evaluate((el) => el.scrollWidth)).toBe(width);
    }
    await direct.close();
    for (const suffix of [previewQuery, '']) {
      await page.goto('/ru/home' + suffix);
      await expect(page.locator('h1:visible')).toHaveText('Дом у реки');
      await checkHeroDesign();
      await checkSharedSections(!!suffix);
    }
    await screenshot('studio-designed');
    await page.setViewportSize({ width: 375, height: 800 });
    await page.goto('/');
    await expect(page.locator('.hero')).not.toHaveCSS('background-color', 'rgb(220, 235, 229)');
    await expect(page.locator('[data-block="stats"]')).toHaveCount(0);
    await checkMobileWidth();
    await screenshot('studio-mobile');
    await expect(language).toBeEnabled();
    await language.press('ArrowDown');
    await page.keyboard.press('End');
    await expect(page.locator('[role="option"][lang=hi]')).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(language).toBeFocused();
    expect(writes).toHaveLength(0);
    await page.getByRole('button', { name: 'Тёмная тема' }).click();
    await expect.poll(() => prefs.theme).toBe('dark');
    for (const [code, content] of Object.entries(translations)) {
      await chooseLanguage(code);
      await expect(page).toHaveURL(process.argv[2] + '/' + code + '/home');
      await expect(html).toHaveClass(/dark/);
      await expect(page.locator('h1')).toHaveText(content.home.blocks[0].title);
      await expect(page.locator('.hero a[href="#services"]')).toContainText(
        messages[code].viewServices
      );
      await expect(page.getByTestId('studio-consultation')).toHaveAttribute(
        'href',
        '/' + code + '/forms/consultation'
      );
      await expect(page.locator('footer')).toContainText(messages[code].footer);
      for (const slug of content.home.blocks[1].services) {
        const card = page.locator(`.card[href="/services/${slug}?lang=${code}"]`);
        await expect(card.locator('h3')).toHaveText(content[slug].title);
      }
      await checkMobileWidth();
      if (code === 'en') await screenshot('studio-english-dark');
      if (code === 'ar') await screenshot('studio-arabic-dark');
    }
    await chooseLanguage('ru');
    await expect(page).toHaveURL(process.argv[2] + '/ru/home');
    await expect(page.locator('h1:visible')).toHaveText('Дом у реки');
    await checkHeroDesign();
    await checkMobileWidth();
    await page.goto('/');
    await expect(html).toHaveClass(/dark/);
    await expect(page).toHaveURL(process.argv[2] + '/');
    await expect(page.locator('h1')).toHaveText('Пространство для жизни');

    // Another application changed all three preferences while Studio was in the background.
    Object.assign(prefs, { locale: 'ar', theme: 'light', accent_color: '#2274ee' });
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    await checkLanguage('ar');
    await expect(html).not.toHaveClass(/dark/);
    await expect(html).toHaveCSS('--brand', '#2274ee');
    await page.locator('.card[href="/services/house?lang=ar"]').click();
    await expect(page.locator('h1')).toHaveText(translations.ar.house.title);
    await expect(page.locator('.back')).toHaveAttribute('href', '/ar/home#services');
    await expect(page.locator('.person')).toHaveAttribute('href', '/specialists/vera?lang=ar');
    await expect(page.locator('.person')).toContainText(translations.ar.vera.title);
    await checkMobileWidth();
    await page.locator('.person').click();
    await expect(page.locator('h1')).toHaveText(translations.ar.vera.title);
    await checkMobileWidth();
    await chooseLanguage('ja');
    await expect(page).toHaveURL(process.argv[2] + '/specialists/vera?lang=ja');
    await expect(page.locator('h1')).toHaveText(translations.ja.vera.title);
    await page.locator('.back').click();
    await expect(page).toHaveURL(process.argv[2] + '/ja/home#services');
    await expect(page.locator('h1')).toHaveText(translations.ja.home.blocks[0].title);

    // Direct preview links keep their language until the visitor explicitly changes it.
    await page.goto('/ru/home' + previewQuery + '#services');
    await expect(page.getByTestId('studio-consultation')).toHaveCount(0);
    await expect(language).toBeEnabled();
    await expect(page.locator('aside')).toHaveText('Предпросмотр');
    await expect(page.locator('h1:visible')).toHaveText('Дом у реки');
    expect(prefs.locale).toBe('ja');
    await chooseLanguage('fr');
    await expect(page.locator('aside')).toHaveText(messages.fr.preview);
    await expect(page.locator('h1')).toHaveText(translations.fr.home.blocks[0].title);
    const preview = new URL(page.url());
    expect(preview.pathname).toBe('/fr/home');
    expect(preview.hash).toBe('#services');
    expect(preview.searchParams.get('preview_token') === process.env.PREVIEW_TOKEN).toBe(true);
    for (const url of ['/services/missing', '/specialists/missing', '/missing', '/unknown/home']) {
      expect((await page.goto(url)).status()).toBe(404);
    }
    expect((await page.goto('/ar/missing')).status()).toBe(404);
    await checkLanguage('ar');
    await expect(page.locator('h1')).toHaveText(messages.ar.notFound);
    await expect(page).toHaveURL(process.argv[2] + '/ar/missing');
    expect(prefs.locale).toBe('fr');

    await page.goto('/fr/home');
    const alert = page.locator('.display-tools [role="alert"]');
    const profile_key = prefs.profile_key;

    // A lost request is retried once, conditional on the previous language.
    const beforeLost = writes.length;
    dropWrites = 1;
    await chooseLanguage('de');
    expect(writes.slice(beforeLost)).toEqual([
      { profile_key, locale: 'de' },
      { profile_key, locale: 'de', expected: { locale: 'fr' } },
    ]);
    await expect(alert).toHaveCount(0);

    // Two lost requests must leave the current language and a visible retry.
    const beforeOutage = writes.length;
    dropWrites = 2;
    await language.click();
    await page.locator('[role="option"][lang=pt]').click();
    await expect(alert).toContainText(messages.de.notSaved);
    expect(writes.slice(beforeOutage)).toEqual([
      { profile_key, locale: 'pt' },
      { profile_key, locale: 'pt', expected: { locale: 'de' } },
    ]);
    expect(prefs.locale).toBe('de');
    await checkLanguage('de');
    await alert.getByRole('button', { name: messages.de.retry }).click();
    await checkLanguage('pt');
    await expect(alert).toHaveCount(0);
    expect(prefs.locale).toBe('pt');
    expect(writes).toHaveLength(beforeOutage + 3);

    // Signing out restores the language used before the account took over.
    const savedWrites = writes.length;
    Object.assign(prefs, { profile_key: null, locale: null, theme: null, accent_color: null });
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    await checkLanguage('ru');
    await language.click();
    await page.locator('[role="option"][lang=hi]').click();
    await checkLanguage('hi');
    await page.goto('/');
    await checkLanguage('hi');
    await page.goto('/es');
    await expect(language).toBeEnabled();
    await checkLanguage('es');
    expect(writes).toHaveLength(savedWrites);

    // A real view and submission exercise the anonymous runtime proxy. No form
    // should accumulate views from the catalog or Next.js prefetch requests.
    const consultation = page.getByTestId('studio-consultation');
    const control = (key) => page.getByTestId('public-field-' + key);
    await page.goto('/specialists/vera?lang=en');
    await expect(consultation).toHaveAttribute('href', '/en/forms/consultation?specialist=vera');
    await page.goto('/services/house?lang=ar');
    await expect(consultation).toHaveAttribute('href', /[?&]offer=/);
    await consultation.click();
    await checkLanguage('ar');
    await expect(control('service')).toHaveValue('house');
    await expect(control('specialist')).toHaveValue('vera');
    await expect(control('service').locator('option:checked')).toHaveText(
      translations.ar.house.title
    );
    const offer = page.getByTestId('public-offer-service');
    await expect(offer).toContainText(weeks.ar);
    await control('service').selectOption('interior');
    await expect(offer).toContainText('من 8 أسابيع');
    await expect(offer).not.toContainText(weeks.ar);
    await expect(control('specialist')).toHaveValue('ilya');
    await control('name').fill('Demo');
    await control('contact').selectOption('phone');
    await control('phone').fill('123');
    await control('contact').selectOption('email');
    await expect(control('phone')).toHaveCount(0);
    await control('email').fill('visitor@example.org');
    await page.getByTestId('public-consent').check();
    await checkMobileWidth();
    await screenshot('studio-consultation');
    await page.getByTestId('public-submit').click();
    await expect(page.getByTestId('public-success')).toBeVisible();
  } finally {
    await browser.close();
  }
}

check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
