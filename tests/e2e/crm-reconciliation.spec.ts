import { expect, test, type Page } from '@playwright/test';
import type { Lead } from '../../core/admin/components/forms/types';
import { ADMIN_URL } from './env';
import { browserResponseHeaders as headers } from './helpers';

async function inbox(page: Page, spam = false) {
  const writes: unknown[] = [];
  const locale = 'ru';
  const now = '2026-02-01T01:00:00Z';
  const lead: Lead = {
    id: 'lead-id',
    form_id: 'form-id',
    form_title: { ru: 'Консультация' },
    status: spam ? 'spam' : 'new',
    locale,
    note: '',
    created_at: now,
    consent_at: now,
    version: 2,
    form_version: 3,
    values: { service: 'Дизайн сайта' },
    fields: [
      {
        key: 'service',
        type: 'service',
        label: { ru: 'Услуга' },
        required: true,
        options: [],
        condition: null,
        offer: {
          title: 'Дизайн сайта',
          duration: '12 недель',
          version: 1,
          translation_version: null,
        },
      },
    ],
    files: [],
    history: [],
    deliveries: [{ channel: 'crm', status: 'reconcile', attempts: 1 }],
  };
  await page.route('**/api/**', (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    const send = (json: unknown) => route.fulfill({ headers, json });
    if (path === '/api/auth/me')
      return send({
        id: 'session',
        email: 'manager@example.org',
        username: 'Manager',
        role: 'manager',
        permissions: ['leads:manage'],
      });
    if (path === '/api/auth/session/appearance')
      return send({ profile_key: 'session', accent_color: null, theme: 'light', locale });
    if (path === '/api/geo/locale') return send({ locale });
    if (path === '/api/forms') return send({ forms: [], available_channels: ['crm'] });
    if (path === '/api/leads') return send({ items: [lead], total: 1 });
    if (path === '/api/leads/' + lead.id) return send(lead);
    if (path === '/api/leads/' + lead.id + '/reconcile') {
      expect(req.method()).toBe('POST');
      expect(req.headers()['x-mdhaps-session']).toBe('1');
      const body = req.postDataJSON();
      writes.push(body);
      lead.deliveries[0].status = body.decision === 'received' ? 'sent' : 'pending';
      return send({ ok: true });
    }
    return send({});
  });
  await page.goto(ADMIN_URL + '/forms?tab=leads&lead=' + lead.id);
  await expect(page.getByTestId('lead-offer-service')).toContainText('12 недель');
  return writes;
}

for (const decision of ['received', 'resend']) {
  test('CRM manual review requires explicit confirmation for ' + decision, async ({ page }) => {
    const writes = await inbox(page);
    const action = page.getByTestId('crm-' + decision);
    await expect(action).toBeEnabled();
    await page.setViewportSize({ width: 375, height: 812 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      375
    );
    page.once('dialog', (dialog) => dialog.dismiss());
    await action.click();
    await expect(action).toBeEnabled();
    expect(writes).toEqual([]);
    page.once('dialog', (dialog) => dialog.accept());
    await action.click();
    await expect.poll(() => writes).toEqual([{ decision, attempts: 1 }]);
    await expect(page.getByTestId('crm-resend')).toHaveCount(0);
    await expect(page.getByTestId('crm-received')).toHaveCount(0);
    await expect(page.getByTestId('lead-offer-service')).toContainText('12 недель');
  });
}

test('a lead marked as spam cannot be reconciled', async ({ page }) => {
  const writes = await inbox(page, true);
  await expect(page.getByTestId('crm-resend')).toHaveCount(0);
  await expect(page.getByTestId('crm-received')).toHaveCount(0);
  expect(writes).toEqual([]);
});
