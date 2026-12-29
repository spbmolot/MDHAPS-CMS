import { expect, test } from '@playwright/test';

import { API_URL, SITE_URL } from './env';
import { apiHeaders } from './helpers';

// This test owns the service/specialist schemas. Run against a fresh isolated CMS.
test.skip(process.env.E2E_FORM_CATALOG !== '1', 'Requires an empty E2E database');
test.describe.configure({ mode: 'serial', timeout: 120_000 });

const api = API_URL + '/api';
const slug = 'catalog-quote';
const sites = [
  { theme: 'Default', url: SITE_URL, target: 'service-51' },
  { theme: 'Studio', url: process.env.E2E_STUDIO_URL, target: 'service-52' },
];
const title = (target: string) => 'House ' + target.slice(-2);
const translation = (target: string) => api + '/i18n/content/service/' + target + '/translations';

test.beforeAll(async ({ request }) => {
  const headers = await apiHeaders(request);
  const add = async (url: string, data: object) => {
    const response = await request.post(url, { headers, data });
    expect(response.ok(), await response.text()).toBeTruthy();
  };
  await add(api + '/i18n/locales', {
    code: 'ru',
    name: 'Russian',
    native_name: 'Русский',
    is_default: true,
  });
  for (const name of ['specialist', 'service']) {
    const fields = name === 'service' ? ['title', 'duration', 'specialist'] : ['title'];
    await add(api + '/content-types', {
      name,
      label: name,
      fields: fields.map((key) => ({ name: key, type: 'text', label: key })),
    });
    for (let index = 1; index <= 52; index++) {
      const number = index.toString().padStart(2, '0');
      await add(api + '/content/' + name, {
        slug: name + '-' + number,
        status: 'published',
        fields:
          name === 'service'
            ? { title: 'Проект ' + number, specialist: 'specialist-52' }
            : { title: 'Expert ' + number },
      });
    }
  }
  for (const { target } of sites) {
    await add(translation(target), {
      locale_code: 'en',
      status: 'published',
      fields: { title: title(target), duration: 'From 12 weeks' },
    });
  }
  await add(api + '/forms', {
    slug,
    title: { en: 'Consultation' },
    submit_label: { en: 'Send' },
    published: true,
    fields: ['service', 'specialist', 'text', 'file'].map((type) => ({
      key: type,
      label: { en: type },
      type,
      required: true,
    })),
  });
});

for (const { theme, url, target } of sites) {
  test(
    theme + ' preserves the signed choice and file when quoted terms change',
    async ({ page, request }) => {
      test.skip(!url, 'Set E2E_STUDIO_URL to include Studio');
      const headers = await apiHeaders(request);
      const form = url + '/en/forms/' + slug;
      const service = page.getByTestId('public-field-service');
      const specialist = page.getByTestId('public-field-specialist');
      const serviceSearch = page.getByTestId('public-search-service');
      const terms = page.getByTestId('public-offer-service');
      const text = page.getByTestId('public-field-text');
      const file = page.getByTestId('public-field-file');
      const confirm = page.getByTestId('public-confirm-service');
      const submit = page.getByTestId('public-submit');
      const seen: string[] = [];
      page.on('request', (request) => {
        if (request.method() === 'POST' && /\/(view|submit)$/.test(request.url())) {
          seen.push(request.url().split('/').pop()!);
        }
      });
      await page.goto(form);
      await expect(service).toBeEnabled();
      await expect(service.locator('option')).toHaveCount(51);
      await page.getByTestId('public-more-service').click();
      await expect(service.locator('option')).toHaveCount(53);
      await serviceSearch.fill(title(target));
      await expect(service.locator('option')).toHaveCount(2);
      await service.selectOption(target);
      await expect(specialist).toHaveValue('specialist-52');
      await expect(terms).toContainText('From 12 weeks');
      const noResults = page.waitForResponse((response) =>
        response.url().includes('q=unavailable')
      );
      await serviceSearch.fill('unavailable');
      await noResults;
      await expect(service.locator('option')).toHaveCount(2);
      await expect(service).toHaveValue(target);
      await page.getByTestId('public-search-specialist').fill('Expert 51');
      await specialist.selectOption('specialist-51');
      await text.fill('Keep my message');
      await file.setInputFiles({
        name: 'brief.pdf',
        mimeType: 'application/pdf',
        buffer: Buffer.from('%PDF-1.7\n% example\n%%EOF'),
      });
      await page.getByTestId('public-consent').check();
      const quote = await request.get(api + '/public/forms/' + slug, {
        params: { locale: 'en', link_service: target },
      });
      const signed = (await quote.json()).fields[0].options[0].offer.token;
      const edited = await request.put(translation(target) + '/en', {
        headers,
        data: { fields: { title: 'New ' + title(target), duration: 'From 16 weeks' } },
      });
      expect(edited.ok(), await edited.text()).toBeTruthy();
      await submit.click();
      await expect(confirm).toBeFocused();
      await expect(confirm).not.toBeChecked();
      await expect(terms).toContainText('From 12 weeks');
      await expect(terms).toContainText('From 16 weeks');
      await expect(text).toHaveValue('Keep my message');
      await expect(file).toHaveValue(/brief\.pdf$/);
      await expect(specialist).toHaveValue('specialist-51');
      await submit.click();
      await expect(confirm).toBeFocused();
      expect(seen).toEqual(['view', 'submit']);
      await confirm.check();
      await submit.click();
      await expect(page.getByTestId('public-success')).toBeVisible();
      expect(seen).toEqual(['view', 'submit', 'submit']);
      const leads = await request.get(api + '/leads', { headers });
      const lead = (await leads.json()).items[0];
      expect(lead.values).toMatchObject({
        service: target,
        specialist: 'specialist-51',
        text: 'Keep my message',
      });
      expect(lead.fields[0].offer).toMatchObject({
        title: 'New ' + title(target),
        duration: 'From 16 weeks',
        previous: { title: title(target), duration: 'From 12 weeks' },
      });
      expect(lead.fields[1].offer.title).toBe('Expert 51');

      // Both choices are outside the first page. Loading the rest must not duplicate them.
      await page.goto(form + '?service=' + target + '&specialist=specialist-51');
      await expect(service).toHaveValue(target);
      await expect(specialist).toHaveValue('specialist-51');
      await page.getByTestId('public-more-service').click();
      await expect(service.locator('option')).toHaveCount(53);
      await expect(service).toHaveValue(target);

      // A quote from a detail page can change before the visitor even opens the form.
      await page.setViewportSize({ width: 360, height: 760 });
      await page.goto(form + '?offer=' + encodeURIComponent(signed));
      await expect(service).toHaveValue(target);
      await expect(specialist).toHaveValue('specialist-52');
      await expect(terms).toContainText('From 12 weeks');
      await expect(terms).toContainText('From 16 weeks');
      await expect(confirm).not.toBeChecked();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
        true
      );
      await confirm.check();
      await service.selectOption('service-01');
      await expect(terms).toHaveCount(0);
      await service.selectOption(target);
      await expect(confirm).not.toBeChecked();
    }
  );
}

test('An unpublished choice can be replaced without losing the attachment', async ({
  page,
  request,
}) => {
  const headers = await apiHeaders(request);
  const service = page.getByTestId('public-field-service');
  const file = page.getByTestId('public-field-file');
  const text = page.getByTestId('public-field-text');
  const submit = page.getByTestId('public-submit');
  await page.goto(SITE_URL + '/en/forms/' + slug + '?service=service-01');
  await expect(service).toHaveValue('service-01');
  await text.fill('Keep this brief');
  await file.setInputFiles({
    name: 'brief.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('%PDF-1.7\n% example\n%%EOF'),
  });
  await page.getByTestId('public-consent').check();

  const removed = await request.post(api + '/content/service/service-01/unpublish', { headers });
  expect(removed.ok(), await removed.text()).toBeTruthy();
  await submit.click();
  await expect(service).toHaveValue('');
  await expect(service).toBeFocused();
  await service.selectOption('service-02');
  await expect(service.locator('option[value="service-01"]')).toHaveCount(0);
  await expect(text).toHaveValue('Keep this brief');
  await expect(file).toHaveValue(/brief\.pdf$/);
  await submit.click();
  await expect(page.getByTestId('public-success')).toBeVisible();
});
