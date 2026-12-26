import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('translation checks report omissions per field and retry without saving', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const toggle = async (action: 'enable' | 'disable') => {
    const response = await request.post(API_URL + '/api/plugins/translation-check/' + action, {
      headers,
    });
    expect(response.ok()).toBeTruthy();
  };
  await login(page);
  await page.goto(ADMIN_URL + '/plugins');
  await page.getByRole('button', { name: 'Sync with server' }).click();
  const card = page.getByTestId('plugin-translation-check');
  await expect(card).toBeVisible();
  const enable = card.getByRole('button', { name: 'Enable' });
  const initiallyDisabled = await enable.isVisible();
  const locale = await request.post(API_URL + '/api/i18n/locales', {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());
  const slug = 'translation-check-' + Date.now();
  const posts = API_URL + '/api/content/post';
  const translations = API_URL + '/api/i18n/content/post/' + slug + '/translations';
  const created = await request.post(posts, {
    headers,
    data: {
      slug,
      status: 'draft',
      fields: {
        title: 'Hello {name}, 12 of 12',
        excerpt: 'Price: 5.50, 10-20',
        body: '<p>Order {<strong>order</strong>2}</p>',
      },
    },
  });
  expect(created.status()).toBe(201);
  try {
    // Preserve fields added by other plugins, e.g. SEO copies the title and excerpt.
    const original = await created.json();
    if (initiallyDisabled) await enable.click();
    await expect(card.getByRole('button', { name: 'Disable' })).toBeVisible();
    const seed = await request.post(translations, {
      headers,
      data: {
        locale_code: 'ru',
        status: 'draft',
        fields: {
          ...original.fields,
          title: 'Привет, 12',
          excerpt: 'Цена: ٥٫٥٠, 10–20',
          body: '<p>Заказ {name} 12</p>',
        },
      },
    });
    expect(seed.status()).toBe(201);
    const open = async () => {
      await page.goto(ADMIN_URL + '/content/edit?type=post&slug=' + slug);
      await page.getByRole('button', { name: /Translations/ }).click();
      await page.getByTestId('translation-ru').getByRole('button', { name: 'Edit' }).click();
      await expect(page.locator('#translation-title')).toHaveValue('Привет, 12');
    };
    await open();
    const panel = page.getByRole('region', { name: 'Check translation' });
    const check = panel.getByRole('button');
    await check.click();
    const issues = panel.getByRole('listitem');
    await expect(issues).toHaveCount(2);
    await expect(issues.filter({ has: page.locator('[title="title"]') })).toContainText(
      '{name}, 12'
    );
    await expect(issues.filter({ has: page.locator('[title="body"]') })).toContainText('{order2}');
    await page.locator('#translation-title').fill('Привет {name}, 12 из 12');
    await expect(issues).toHaveCount(0);
    await page.locator('#translation-body').fill('Заказ {order2}');
    await toggle('disable');
    await check.click();
    await expect(panel.getByRole('alert')).toBeVisible();
    await toggle('enable');
    await check.click();
    await expect(panel.getByRole('status')).toHaveText('No missing numbers or placeholders.');
    await expect(page.locator('#translation-title')).toHaveValue('Привет {name}, 12 из 12');
    await toggle('disable');
    await page.goto(ADMIN_URL + '/plugins');
    await open();
    await expect(panel).toHaveCount(0);
  } finally {
    await toggle(initiallyDisabled ? 'disable' : 'enable');
    await request.delete(posts + '/' + slug, { headers });
  }
});
