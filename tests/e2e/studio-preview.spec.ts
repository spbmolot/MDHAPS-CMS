import { expect, test } from '@playwright/test';

import { API_URL } from './env';
import { apiHeaders } from './helpers';

// Creates types, languages and drafts. Only run on an empty disposable installation.
test.skip(process.env.E2E_STUDIO_PREVIEW !== '1', 'Requires an empty Studio test installation');

test('Studio previews a localized service edition and an unpublished specialist in isolation', async ({
  page,
  request,
}) => {
  const api = API_URL + '/api';
  const site = process.env.E2E_STUDIO_URL;
  if (!site) throw new Error('Missing E2E_STUDIO_URL');
  const headers = await apiHeaders(request);
  const add = async (path: string, data: object) => {
    const response = await request.post(api + path, { headers, data });
    expect(response.ok(), await response.text()).toBeTruthy();
    return response.json();
  };
  await add('/i18n/locales', { code: 'fr', name: 'French', native_name: 'Français' });
  for (const name of ['specialist', 'service']) {
    const props =
      name === 'service'
        ? ['title', 'summary', 'specialist', 'minimum_weeks']
        : ['title', 'summary', 'role'];
    await add('/content-types', {
      name,
      label: name,
      fields: props.map((key) => ({
        name: key,
        type: key === 'minimum_weeks' ? 'number' : 'text',
        label: key,
      })),
    });
  }
  await add('/content/specialist', {
    slug: 'mia',
    status: 'draft',
    fields: { title: 'Mia', role: 'Expert', summary: 'Private biography' },
  });
  const fields = {
    title: 'Original house',
    summary: 'Project',
    specialist: 'mia',
    minimum_weeks: 12,
  };
  await add('/content/service', { slug: 'house', status: 'published', fields });
  const translation = await add('/i18n/content/service/house/translations', {
    locale_code: 'fr',
    status: 'published',
    fields: { title: 'Maison', summary: 'Catalogue' },
  });
  const path = '/editorial/service/house';
  const first = await add(path, {
    action: 'save',
    base_version: 1,
    expected_lock: null,
    expected_id: null,
    fields: { ...fields, minimum_weeks: 16 },
  });
  const edition = await add(path, {
    action: 'save',
    base_version: 1,
    expected_lock: first.lock,
    expected_id: first.id,
    locale: 'fr',
    translation_id: translation.id,
    translation_version: 1,
    fields: { title: 'Maison sur mesure', summary: 'Projet' },
  });
  const token = (await add(path + '/' + edition.id + '/preview', {})).preview_token;
  const expert = (await add('/content/specialist/mia/preview-token', {})).preview_token;
  const service = site + '/services/house?lang=fr';
  const specialist = site + '/specialists/mia';
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(service);
  await expect(page.locator('h1')).toHaveText('Maison');
  await expect(page.locator('article small')).toHaveText('À partir de 12 semaines');
  const preview = await page.goto(service + '&preview_token=' + token);
  expect(preview?.headers()['x-robots-tag']).toContain('noindex');
  expect(preview?.headers()['referrer-policy']).toBe('no-referrer');
  await expect(page.locator('h1')).toHaveText('Maison sur mesure');
  await expect(page.locator('article small')).toHaveText('À partir de 16 semaines');
  await expect(page.getByText('Private biography')).toHaveCount(0);
  await expect(page.locator('article a.person')).toHaveCount(0);
  expect((await page.goto(service + '&preview_token=' + expert))?.status()).toBe(404);
  expect((await page.goto(specialist))?.status()).toBe(404);
  expect((await page.goto(specialist + '?preview_token=' + token))?.status()).toBe(404);
  await page.goto(specialist + '?preview_token=' + expert);
  await expect(page.locator('h1')).toHaveText('Mia');
  await expect(page.getByText('Private biography')).toBeVisible();
  await page.goto(service);
  await expect(page.locator('h1')).toHaveText('Maison');
});
