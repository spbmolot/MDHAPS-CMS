import { expect, test, type Page } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL } from './env';
import { apiHeaders, browserResponseHeaders } from './helpers';

async function expectDurationChange(tab: Page) {
  const diff = tab.getByTestId('source-diff');
  const duration = diff.getByTestId('translation-change-duration');
  await expect(duration.locator('del')).toHaveText('12');
  await expect(duration.locator('ins')).toHaveText('16');
  await expect(diff.getByTestId('translation-change-title')).toHaveCount(0);
}

test('the login form waits for JavaScript before accepting credentials', async ({ browser }) => {
  const page = await browser.newPage({ javaScriptEnabled: false });
  try {
    await page.goto(ADMIN_URL + '/login');
    await expect(page.locator('form')).toHaveAttribute('method', 'post');
    await expect(page.locator('#email')).toBeDisabled();
    await expect(page.locator('#password')).toBeDisabled();
    await expect(page.locator('button[type=submit]')).toBeDisabled();
  } finally {
    await page.close();
  }
});

test('ten language matrix restores filters at login and jumps between distant pages on mobile', async ({
  page,
}) => {
  const locales = 'en fr de ja zh ar pt ru es hi'.split(' ').map((code) => ({
    code,
    name: code,
    native_name: code,
    is_default: false,
  }));
  const search = new URLSearchParams({
    q: 'Жильё & город',
    content_type: 'post',
    locale: 'ar',
    state: 'draft',
    page: '23',
  });
  const destination = ADMIN_URL + '/translations?' + search;
  // Control the size of the list without writing thousands of fixtures to the shared API.
  await page.route('**/api/i18n/center?*', async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const query = new URL(route.request().url()).searchParams;
    const current = Number(query.get('page') || 1);
    const translations = Object.fromEntries(
      locales.map(({ code }) => [
        code,
        {
          status: 'draft',
          state: 'draft',
          version: 1,
          source_version: 1,
        },
      ])
    );
    await route.fulfill({
      headers: browserResponseHeaders,
      json: {
        page: current,
        page_size: 25,
        total: 5000,
        content_types: ['post'],
        default_locale: null,
        locales,
        counts: {
          draft: query.has('locale') ? 5000 : 50000,
          stale: 0,
          missing: 0,
          published: 0,
          review: 0,
          unknown: 0,
        },
        items: Array.from({ length: 25 }, (_, index) => ({
          id: current + '-' + index,
          slug: 'catalog-' + current + '-' + index,
          content_type: 'post',
          title: 'Жильё & город · السكن والتصميم · 都市と建築',
          status: 'published',
          version: 1,
          translations,
        })),
      },
    });
  });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto(destination + '&next=ignored');
  await page.locator('#email').fill(ADMIN_EMAIL);
  await page.locator('#password').fill(ADMIN_PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(destination);
  const jump = page.getByTestId('translation-page');
  await expect(jump).toHaveValue('23');
  await expect(page.getByTestId('translation-cell-catalog-23-0-ar')).toBeVisible();
  await expect(page.getByTestId('translation-cell-catalog-23-0-zh')).toHaveCount(0);
  await page.getByTestId('translation-locale').selectOption('');
  await expect(page.getByTestId('translation-cell-catalog-1-0-zh')).toBeVisible();
  await jump.fill('196');
  await jump.press('Enter');
  await expect(page.getByTestId('translation-cell-catalog-196-0-ar')).toBeInViewport();
  await page.getByTestId('translation-cell-catalog-196-0-ar').click();
  await expect(page.getByTestId('translation-details')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true
  );
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await expect(page.getByTestId('translation-cell-catalog-197-0-ar')).toBeInViewport();
  await expect(jump).toHaveValue('197');
});

test('changing a service from 12 to 16 weeks flags both translations until each is reviewed', async ({
  page,
  context,
  request,
}, info) => {
  test.setTimeout(150_000);
  const headers = await apiHeaders(request);
  const stamp = Date.now();
  const type = 'service_' + stamp;
  const slug = 'house-' + stamp;
  const schemas = API_URL + '/api/content-types';
  const locales = API_URL + '/api/i18n/locales';
  const content = API_URL + '/api/content/' + type;
  const translations = API_URL + '/api/i18n/content/' + type + '/' + slug + '/translations';
  const center = ADMIN_URL + '/translations';
  const edit = ADMIN_URL + '/content/edit?type=' + type + '&slug=' + slug;
  const cell = (code: string) => page.getByTestId('translation-cell-' + slug + '-' + code);
  const createdLocales: string[] = [];
  const schema = await request.post(schemas, {
    headers,
    data: {
      name: type,
      label: 'Service',
      fields: [
        { name: 'title', label: 'Title', type: 'text', required: true },
        { name: 'duration', label: 'Duration', type: 'text', required: true },
      ],
    },
  });
  expect(schema.status()).toBe(201);
  try {
    for (const [code, name, native_name] of [
      ['ru', 'Russian', 'Русский'],
      ['fr', 'French', 'Français'],
      ['de', 'German', 'Deutsch'],
    ]) {
      const result = await request.post(locales, { headers, data: { code, name, native_name } });
      expect([201, 409]).toContain(result.status());
      if (result.status() === 201) createdLocales.push(code);
    }
    const source = await request.post(content, {
      headers,
      data: {
        slug,
        fields: { title: 'House design', duration: 'From 12 weeks' },
        status: 'published',
      },
    });
    expect(source.status()).toBe(201);
    const { id, version } = await source.json();
    for (const [locale_code, title, duration] of [
      ['ru', 'Проект дома', 'От 12 недель'],
      ['fr', 'Projet de maison', 'À partir de 12 semaines'],
    ]) {
      const result = await request.post(translations, {
        headers,
        data: { locale_code, fields: { title, duration }, status: 'published' },
      });
      expect(result.status()).toBe(201);
    }

    // A link shared with a signed-out translator must keep the original ID.
    const shared = center + '?content_id=' + id;
    await page.goto(shared);
    await expect(page).toHaveURL(ADMIN_URL + '/login?view=translations&content_id=' + id);
    await expect(page.locator('form')).toHaveAttribute('method', 'post');
    await page.locator('#email').fill(ADMIN_EMAIL);
    await page.locator('#password').fill(ADMIN_PASSWORD);
    await page.locator('button[type=submit]').click();
    await expect(page).toHaveURL(shared);
    await expect(cell('fr')).toHaveAttribute('data-state', 'published');
    await page.goto(center);
    await page.getByTestId('translation-search').fill(slug);
    await expect(cell('ru')).toHaveAttribute('data-state', 'published');
    await expect(cell('fr')).toHaveAttribute('data-state', 'published');
    await expect(cell('de')).toHaveAttribute('data-state', 'missing');

    // A translator starts work while the original still promises twelve weeks.
    const french = await context.newPage();
    await french.goto(edit + '&translation=fr');
    await expect(french.locator('#translation-duration')).toHaveValue('À partir de 12 semaines');
    await french.locator('#translation-duration').fill('Dès 12 semaines');

    const editor = await context.newPage();
    await editor.goto(edit);
    await editor.locator('#field-duration').fill('From 16 weeks');
    await editor.getByRole('button', { name: 'Save Changes' }).click();
    await editor.getByTestId('translation-alert').getByRole('link').click();
    await expect(editor).toHaveURL(center + '?content_id=' + id);
    await expectDurationChange(editor);
    await editor.close();

    // Saving a form based on the old source must not clear its warning.
    const saveFrench = french.getByRole('button', { name: 'Save translation' });
    const rejected = french.waitForResponse(
      (res) => res.request().method() === 'PUT' && res.url() === translations + '/fr'
    );
    await saveFrench.click();
    expect((await rejected).status()).toBe(409);
    await expect(french.getByTestId('translation-source-conflict')).toBeVisible();
    await expect(french.locator('#translation-duration')).toHaveValue('Dès 12 semaines');
    await expect(saveFrench).toBeDisabled();
    await french.getByTestId('translation-source-review').click();
    await expect(saveFrench).toBeEnabled();
    await french.close();

    // The center was open before the change. Returning to it refreshes the matrix.
    await page.bringToFront();
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    await expect(cell('ru')).toHaveAttribute('data-state', 'stale');
    await expect(cell('fr')).toHaveAttribute('data-state', 'stale');
    await expect(cell('de')).toHaveAttribute('data-state', 'missing');
    await page.getByTestId('translation-state').selectOption('stale');
    await page.getByTestId('translation-locale').selectOption('ru');
    await cell('ru').click();
    await expectDurationChange(page);
    await page.screenshot({ path: info.outputPath('translation-center.png'), fullPage: true });

    await page.getByTestId('translation-edit').click();
    await expect(page).toHaveURL(edit + '&translation=ru');
    await expectDurationChange(page);
    await expect(page.locator('#translation-duration')).toHaveValue('От 12 недель');
    // A second save with the current source version must not silently clear
    // the warning if the old number is still present.
    const oldNumber = page.waitForEvent('dialog');
    const attempt = page.getByRole('button', { name: 'Save translation' }).click();
    const warning = await oldNumber;
    const prompt = warning.message();
    await warning.dismiss();
    await attempt;
    expect(prompt).toContain('number');
    await expect(page.locator('#translation-duration')).toHaveValue('От 12 недель');
    await page.locator('#translation-duration').fill('От 16 недель');
    await page.getByRole('button', { name: 'Save translation' }).click();
    await expect(page.getByTestId('translation-editor')).toBeHidden();
    expect(await (await request.get(translations + '/ru')).json()).toMatchObject({
      status: 'published',
      source_version: version + 1,
      fields: { duration: 'От 16 недель' },
    });
    expect(await (await request.get(translations + '/fr')).json()).toMatchObject({
      status: 'published',
      source_version: version,
      fields: { duration: 'À partir de 12 semaines' },
    });

    await page.goto(center);
    await page.getByTestId('translation-search').fill(slug);
    await expect(cell('ru')).toHaveAttribute('data-state', 'published');
    await expect(cell('fr')).toHaveAttribute('data-state', 'stale');
    await expect(cell('de')).toHaveAttribute('data-state', 'missing');
    await page.getByTestId('translation-state').selectOption('stale');
    await page.getByTestId('translation-locale').selectOption('ru');
    await expect(page.getByText('No matching entries', { exact: true })).toBeVisible();
    await expect(cell('ru')).toHaveCount(0);
    await page.getByTestId('translation-locale').selectOption('fr');
    await expect(cell('fr')).toHaveAttribute('data-state', 'stale');
  } finally {
    await request.delete(content + '/' + slug, { headers });
    expect.soft((await request.delete(schemas + '/' + type, { headers })).status()).toBe(204);
    for (const code of createdLocales) {
      expect.soft((await request.delete(locales + '/' + code, { headers })).status()).toBe(204);
    }
  }
});
