import { expect, test } from '@playwright/test';

import { alternates, navigation, publicLanguages } from '../../themes/default/lib/i18n/config';

import { API_URL, SITE_URL } from './env';
import { apiHeaders } from './helpers';

test('A primary RTL language keeps the clean URL and disabled languages leave the menu and metadata', () => {
  const languages = publicLanguages(
    [
      { code: 'ar', is_active: true, is_default: true },
      { code: 'en', is_active: true },
      { code: 'de', is_active: false },
      { code: 'nl', is_active: true },
    ],
    'en'
  );
  expect(languages).toEqual({ primary: 'ar', active: ['en', 'ar'] });
  const { localizedHref, stripLocalePrefix } = navigation(languages);
  expect(stripLocalePrefix('/news')).toEqual({ path: '/news', locale: 'ar' });
  expect(stripLocalePrefix('/en/news')).toEqual({ path: '/news', locale: 'en' });
  const metadata = alternates(languages, 'en', (code) => localizedHref(code, '/news'), [
    'en',
    'de',
  ]);
  expect(metadata).toEqual({
    canonical: '/en/news',
    languages: { ar: '/news', en: '/en/news', 'x-default': '/news' },
  });
});

test('Default advertises only published translations and uses the source canonical for a fallback', async ({
  request,
  browser,
}) => {
  test.setTimeout(120_000);
  const headers = await apiHeaders(request);
  const base = API_URL + '/api/content/post';
  const locale = await request.post(API_URL + '/api/i18n/locales', {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());
  const slug = 'language-links-' + Date.now();
  const path = '/blog/' + slug;
  const source = 'Original title ' + slug;
  const translated = 'Перевод ' + slug;
  const translations = API_URL + '/api/i18n/content/post/' + slug + '/translations';
  const page = await browser.newPage({ javaScriptEnabled: false });
  async function check(url: string, title: string, canonical: string, locales: string[]) {
    await expect(async () => {
      const response = await page.goto(SITE_URL + url);
      expect(response?.status()).toBe(200);
      expect(await page.title()).toEqual(title);
      expect(await page.locator('article h1').first().textContent()).toBe(title);
      const russian = canonical === '/ru' + path;
      expect(await page.locator('meta[property="og:locale"]').getAttribute('content')).toBe(
        russian ? 'ru_RU' : 'en_US'
      );
      const article = await page
        .locator('article script[type="application/ld+json"]')
        .first()
        .textContent();
      expect(JSON.parse(article!).inLanguage).toBe(russian ? 'ru' : 'en');
      const href = await page
        .locator('link[rel=canonical]')
        .getAttribute('href', { timeout: 2500 });
      expect(new URL(href!).pathname).toBe(canonical);
      const links = await page
        .locator('link[rel=alternate][hreflang]')
        .evaluateAll((items) =>
          Object.fromEntries(
            items.map((el) => [
              el.getAttribute('hreflang'),
              new URL(el.getAttribute('href')!).pathname,
            ])
          )
        );
      expect(Object.keys(links).sort()).toEqual([...locales].sort());
      for (const code of locales) expect(links[code]).toBe(code === 'ru' ? '/ru' + path : path);
    }).toPass({ timeout: 25000 });
  }
  try {
    expect(
      (
        await request.post(base, {
          headers,
          data: { slug, fields: { title: source, body: 'Text' }, status: 'published' },
        })
      ).status()
    ).toBe(201);
    await check(path, source, path, ['en', 'x-default']);
    await check('/ru' + path, source, path, []);
    expect(
      (
        await request.post(translations, {
          headers,
          data: { locale_code: 'ru', fields: { title: translated }, status: 'published' },
        })
      ).status()
    ).toBe(201);
    await check(path, source, path, ['en', 'ru', 'x-default']);
    await check('/ru' + path, translated, '/ru' + path, ['en', 'ru', 'x-default']);
    expect((await request.delete(translations + '/ru', { headers })).status()).toBe(204);
    await check(path, source, path, ['en', 'x-default']);
    await check('/ru' + path, source, path, []);
  } finally {
    await page.close();
    await request.delete(base + '/' + slug, { headers });
    if (locale.status() === 201)
      await request.delete(API_URL + '/api/i18n/locales/ru', { headers });
  }
});
