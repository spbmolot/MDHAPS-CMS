import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

import { expect } from '@playwright/test';

import { test } from './appearance';
import { ADMIN_EMAIL, ADMIN_URL, API_URL } from './env';
import { login } from './helpers';
import { watchPrefetch } from './next-prefetch';

// Exercise decisions only on a disposable local installation. No real owner approvals.
test.skip(
  process.env.E2E_LAUNCH !== '1' ||
    ![ADMIN_URL, API_URL].every((url) =>
      ['127.0.0.1', 'localhost', '[::1]'].includes(new URL(url).hostname)
    ),
  'Requires an isolated local launch test site'
);

const titles = {
  en: 'Launch review',
  de: 'Startprüfung',
  fr: 'Vérification avant lancement',
  es: 'Revisión del lanzamiento',
  pt: 'Revisão de lançamento',
  zh: '上线检查',
  ja: '公開前チェック',
  hi: 'लॉन्च की जाँच',
  ar: 'مراجعة الإطلاق',
  ru: 'Проверка запуска',
};

test('launch review, manual confirmation, private export and revocation', async ({
  page,
  preferences,
}) => {
  test.setTimeout(180_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const beforeLeaving = watchPrefetch(page, errors);
  const report = () =>
    page.waitForResponse(
      (res) =>
        new URL(res.url()).pathname === '/api/launch' &&
        res.request().method() === 'GET' &&
        res.ok()
    );
  const row = page.locator('section[data-check="capacity"]');
  const rows = page.locator('section[data-check]');
  const shot = async (label: string) => {
    if (process.env.MDHAPS_TEST_SCREENSHOTS) {
      await page.screenshot({
        path: join(process.env.MDHAPS_TEST_SCREENSHOTS, 'launch-' + label + '.png'),
        fullPage: true,
        style: '#workspace-sidebar > div:has(a[href$="/profile"]) { visibility:hidden !important }',
      });
    }
  };
  await page.setViewportSize({ width: 1440, height: 1000 });
  await login(page);
  // Use the same sidebar as an editor. Replacing the document twenty times
  // would repeatedly start (and abort) speculative requests in WebKit.
  const navigate = async (path: '/profile' | '/launch') => {
    await page.locator(`#workspace-sidebar a[href$="${path}"]`).click();
    await expect(page).toHaveURL(ADMIN_URL + path);
  };
  for (const [locale, title] of Object.entries(titles)) {
    await navigate('/profile');
    await page.getByTestId('profile-language').selectOption(locale);
    await expect.poll(async () => (await preferences()).locale).toBe(locale);
    const loaded = report();
    await navigate('/launch');
    const data = await (await loaded).json();
    expect(data.can_decide).toBe(true);
    expect(data.items.length).toBeGreaterThan(0);
    await expect(rows).toHaveCount(data.items.length);
    await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('lang', locale);
    if (locale === 'ar') {
      await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
      await shot('ar');
    }
  }
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 960 });
    await expect(row).toContainText('Нужна проверка');
    for (const [code, guide, command] of [
      ['restore', 'releases', 'python core/api/scripts/backup.py restore --help'],
      ['capacity', 'seo', 'python tests/load/scale_run.py --help'],
    ]) {
      const help = page.locator('section[data-check="' + code + '"] details');
      const toggle = help.locator('summary');
      await toggle.press('Enter');
      await expect(help.locator('code').first()).toHaveText('docs/ru/' + guide + '.md');
      await expect(help.locator('code').last()).toHaveText(command);
      await expect(help.locator('code').last()).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
        true
      );
      await toggle.press('Space');
      await expect(help.locator('code').last()).toBeHidden();
    }
    await page.evaluate(() => window.scrollTo(0, 0));
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
      true
    );
    await shot('ru-' + width);
  }

  const refreshed = report();
  await page.getByRole('button', { name: 'Проверить снова' }).click();
  const checks = await (await refreshed).json();
  await expect(rows).toHaveCount(checks.items.length);

  let repeatedChecks = 0;
  page.on('request', (request) => {
    if (new URL(request.url()).pathname === '/api/launch') repeatedChecks++;
  });
  const decide = async (decision: 'verified' | 'revoked') => {
    await row.locator('button[aria-expanded]').click();
    await row.locator('input').fill('QA-20');
    const applied = page.waitForResponse(
      (res) =>
        new URL(res.url()).pathname === '/api/launch/decisions' && res.request().method() === 'POST'
    );
    await row.locator('button[type=submit]').click();
    const response = await applied;
    expect(response.status()).toBe(200);
    expect(response.request().postDataJSON().decision).toBe(decision);
    return response.json();
  };

  const exportReport = async (count: number, verified: boolean) => {
    const next = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Отчёт для клиента' }).click();
    const file = await next;
    expect(file.suggestedFilename()).toMatch(/^mdhaps-launch-\d{4}-\d{2}-\d{2}\.html$/);
    const html = await readFile(await file.path(), 'utf8');
    expect(html).toContain('Проверка запуска');
    expect(html.includes('Подтверждено вручную')).toBe(verified);
    expect(html.match(/<tr>/g)).toHaveLength(count + 1);
    expect(html).not.toMatch(/QA-20|snapshot|_basis|[a-f0-9]{64}|<script/i);
    expect(html).not.toContain(ADMIN_EMAIL);
    if (!verified && process.env.MDHAPS_TEST_SCREENSHOTS) {
      await file.saveAs(join(process.env.MDHAPS_TEST_SCREENSHOTS, 'launch-client-ru.html'));
    }
  };

  const confirmed = await decide('verified');
  try {
    await expect(row).toContainText('Подтверждено вручную');
    await exportReport(confirmed.items.length, true);
  } finally {
    await decide('revoked');
  }
  await expect(row).toContainText('Нужна проверка');
  expect(repeatedChecks).toBe(0);
  await beforeLeaving();
  await page.reload();
  await expect(row).toContainText('Нужна проверка');
  await exportReport(checks.items.length, false);
  expect(errors).toEqual([]);
});
