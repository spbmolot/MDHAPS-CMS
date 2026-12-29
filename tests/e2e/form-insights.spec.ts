import { expect, test, type Page } from '@playwright/test';
import { formLabels } from '../../core/admin/components/analytics/formLabels';
import type { Insights } from '../../core/admin/components/analytics/EditorReport';
import { ADMIN_URL } from './env';
import { browserResponseHeaders as headers } from './helpers';

const field = { key: 'phone', type: 'tel', options: [], label: { ru: 'Телефон', ja: '電話' } };

async function weekly(page: Page, manage = true, locale = 'ru', missing = false) {
  const report: Insights = {
    start: '2026-01-05',
    end: '2026-01-11',
    generated_at: '2026-01-12T01:00:00Z',
    archived: true,
    history: 'full',
    views: 42,
    previous_views: 60,
    sources: [],
    declines: [],
    gaps: [],
    updates: [],
    translations: [
      {
        slug: 'home',
        title: 'Home',
        path: '/fr/',
        locale: 'fr',
        content_type: 'page',
        content_id: 'home-page',
        state: 'missing',
        views: 10,
      },
    ],
    can_forms: manage,
    can_translate: true,
    can_content: true,
    form_warnings: ['unmatched'],
    funnel: [
      {
        slug: 'contact',
        version: 2,
        locale: 'ja',
        opens: 10,
        started: 8,
        submits: 4,
        pending: 0,
        abandoned: 6,
        fields: [{ field: 'phone', stops: 4 }],
      },
      {
        slug: 'contact',
        version: 3,
        locale: 'ru',
        opens: 0,
        started: 0,
        submits: 0,
        pending: 0,
        abandoned: 0,
        fields: [],
        incomplete: true,
        unmatched: 1,
      },
    ],
    recommendations: [
      { kind: 'funnel', index: 0 },
      { kind: 'translations', index: 0 },
    ],
  };
  if (missing) {
    report.form_warnings = ['missing'];
    report.funnel = [];
    report.recommendations = report.recommendations.filter((item) => item.kind !== 'funnel');
  }
  await page.route('**/api/**', (route) => {
    const request = route.request();
    const send = (json: unknown) => route.fulfill({ headers, json });
    const path = new URL(request.url()).pathname;
    if (path === '/api/auth/me')
      return send({
        id: 'session',
        email: 'editor@example.org',
        username: 'Editor',
        role: 'editor',
        permissions: [
          'analytics:read',
          'content:read',
          'versions:read',
          'translations:read',
          ...(manage ? ['forms:manage'] : []),
        ],
      });
    if (path === '/api/auth/session/appearance')
      return send({ profile_key: 'session', accent_color: null, theme: 'light', locale });
    if (path === '/api/geo/locale') return send({ locale });
    if (path === '/api/analytics/weekly') return send({ enabled: true, ...report });
    if (path === '/api/forms')
      return send({
        available_channels: [],
        forms: [
          {
            id: 'form',
            slug: 'contact',
            version: 3,
            published: true,
            channels: [],
            title: { ja: '相談' },
            description: {},
            submit_label: { ja: '送信' },
            fields: [field],
            views: 10,
            submissions: 4,
            counts: {},
          },
        ],
      });
    return send({});
  });
  await page.goto(ADMIN_URL + '/analytics?tab=weekly');
}

test('weekly form report opens the current field in its language and links to the translation', async ({
  page,
}) => {
  await weekly(page);
  const warnings = page.getByTestId('analytics-form-coverage');
  await expect(warnings).toContainText(formLabels.ru.unmatched);
  const complete = page.locator('#finding-funnel-0');
  await expect(complete).toContainText('contact · v2 · JA');
  await expect(complete.locator('dd')).toHaveText(['10', '8', '4', '6']);
  const partial = page.locator('#finding-funnel-1');
  await expect(partial).toContainText('contact · v3 · RU');
  await expect(partial.locator('dd')).toHaveText(['—', '—', '—', '—']);
  await expect(partial).not.toContainText('%');
  await expect(page.getByTestId('analytics-recommendation-translations')).toHaveAttribute(
    'href',
    /\/translations\?content_id=home-page&locale=fr$/
  );
  await page.setViewportSize({ width: 375, height: 812 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.getByTestId('analytics-recommendation-funnel').click();
  await expect(page.getByTestId('forms-language')).toHaveValue('ja');
  await expect(page.getByTestId('forms-field-label')).toHaveValue('電話');
  await expect(page.getByTestId('forms-builder')).toContainText(formLabels.ru.changed);
});

test('an analyst without form management can inspect the findings without opening the builder', async ({
  page,
}) => {
  await weekly(page, false);
  await expect(page.getByTestId('analytics-recommendation-funnel')).toHaveAttribute(
    'href',
    /#finding-funnel-0$/
  );
  await expect(page.locator('#finding-funnel-0 a')).toHaveCount(0);
});

for (const locale of Object.keys(formLabels) as (keyof typeof formLabels)[]) {
  test('a missing form sample is explained in ' + locale, async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await weekly(page, true, locale, true);
    await expect(page.getByTestId('analytics-form-coverage')).toContainText(
      formLabels[locale].missing
    );
    await expect(page.getByTestId('analytics-recommendation-funnel')).toHaveCount(0);
    await expect(page.locator('html')).toHaveAttribute('dir', locale === 'ar' ? 'rtl' : 'ltr');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      375
    );
  });
}
