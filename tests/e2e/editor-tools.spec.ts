import { expect, test } from '@playwright/test';

import { test as appearanceTest } from './appearance';
import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('plan a draft, move its date and resolve a private field discussion', async ({
  page,
  request,
}) => {
  test.setTimeout(150_000);
  const headers = await apiHeaders(request);
  const slug = 'plan-' + Date.now();
  const api = API_URL + '/api/content/post';
  const created = await request.post(api, {
    headers,
    data: { slug, status: 'draft', fields: { title: slug, body: '<p>Editorial</p>' } },
  });
  expect(created.status()).toBe(201);
  const content = await created.json();
  try {
    await login(page);
    await page.setViewportSize({ width: 1400, height: 1250 });
    await page.goto(ADMIN_URL + '/calendar');
    const [tomorrow, next] = await page.evaluate(() =>
      [1, 2].map((offset) => {
        const d = new Date();
        d.setDate(d.getDate() + offset);
        return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
      })
    );
    const item = 'calendar-item-publish-post-' + slug;
    const day = (date: string) => page.getByTestId('calendar-day-' + date);
    const time = page.getByTestId('calendar-time');
    await page.getByTestId('calendar-queue').getByTestId(item).click();
    await time.fill(tomorrow + 'T11:25');
    await page.getByTestId('calendar-save').click();
    await expect(day(tomorrow).getByTestId(item)).toBeVisible();
    // A separate drag source cannot reschedule an item, even with its known ID.
    await day(tomorrow).evaluate((cell, id) => {
      const external = document.createElement('button');
      external.textContent = 'External source';
      external.draggable = true;
      external.ondragstart = (event) => {
        event.dataTransfer!.setData('application/x-mdhaps-calendar', id);
        event.dataTransfer!.setData('text/plain', id);
        external.dataset.started = 'yes';
      };
      cell.append(external);
    }, content.id + '-publish');
    const external = day(tomorrow).getByRole('button', { name: 'External source' });
    await external.dragTo(day(next));
    await expect(external).toHaveAttribute('data-started', 'yes');
    await expect(time).toHaveCount(0);
    await day(tomorrow).getByTestId(item).dragTo(day(next));
    await expect(time).toHaveValue(new RegExp('^' + next + 'T11:25'));
    await page.getByTestId('calendar-save').click();
    await expect(day(next).getByTestId(item)).toBeVisible();
    await expect(day(tomorrow).getByTestId(item)).toHaveCount(0);
    await page.setViewportSize({ width: 390, height: 844 });
    await day(next).getByTestId(item).click();
    await expect(time).toHaveValue(new RegExp('^' + next + 'T11:25'));
    await page.keyboard.press('Escape');
    await page.goto(ADMIN_URL + '/content/edit?type=post&slug=' + slug);
    await page.getByTestId('discuss-title').click();
    await expect(page.getByTestId('discussion-target')).toHaveValue('title');
    await page.getByTestId('discussion-body').fill('Check the date <b>before release</b>');
    await page.getByTestId('discussion-add').click();
    await expect(page.getByText('Check the date <b>before release</b>')).toBeVisible();
    await page.getByTestId('discussion-reply').click();
    await page.getByTestId('discussion-answer').fill('Verified by editor');
    await page.getByTestId('discussion-send').click();
    await expect(page.getByText('Verified by editor')).toBeVisible();
    await page.getByTestId('discussion-resolve').click();
    await expect(page.getByTestId('discussion-reply')).toHaveCount(0);
    await expect
      .poll(async () => {
        const response = await request.get(API_URL + '/api/editor-discussions/' + content.id, {
          headers,
        });
        return (await response.json()).items[0].resolved_at;
      })
      .toBeTruthy();
    await page.reload();
    await page.getByTestId('discuss-title').click();
    await expect(page.getByText('Verified by editor')).toBeVisible();
    await expect(page.getByTestId('discussion-reply')).toHaveCount(0);
  } finally {
    await request.delete(api + '/' + slug, { headers });
  }
});

appearanceTest(
  'search all titles, keep the query across pages and page the queue independently in RTL',
  async ({ page, request, preferences }) => {
    test.setTimeout(150_000);
    const headers = await apiHeaders(request);
    const api = API_URL + '/api/content/post';
    const stamp = String(Date.now());
    const term = 'КАТАЛОГ ' + stamp;
    const created: string[] = [];
    try {
      for (let i = 0; i < 11; i++) {
        const slug = 'queue-' + stamp + '-' + i;
        const response = await request.post(api, {
          headers,
          data: {
            slug,
            status: 'draft',
            fields: { title: 'Каталог ' + stamp + ' · ' + i, body: '<p>Body</p>' },
          },
        });
        expect(response.status()).toBe(201);
        created.push(slug);
      }
      await login(page);
      await page.goto(ADMIN_URL + '/content?type=post');
      const main = page.getByRole('main');
      const search = main.getByRole('searchbox');
      await search.fill(term);
      const matches = main.getByRole('link', { name: new RegExp('Каталог ' + stamp + ' · ') });
      await expect(matches).toHaveCount(10);
      const firstPage = await matches.allTextContents();
      await main.getByRole('button', { name: 'Next', exact: true }).click();
      await expect(matches).toHaveCount(1);
      expect(firstPage).not.toContain(await matches.first().textContent());
      await expect(search).toHaveValue(term);
      await search.fill(created[0]);
      await expect(main.getByRole('button', { name: 'Next', exact: true })).toHaveCount(0);
      await expect(
        main.getByRole('link', { name: 'Каталог ' + stamp + ' · 0', exact: true })
      ).toBeVisible();
      await page.getByRole('button', { name: 'Language' }).click();
      await page.getByRole('option', { name: 'العربية' }).click();
      await expect.poll(preferences).toMatchObject({ locale: 'ar' });
      await page.setViewportSize({ width: 360, height: 740 });
      await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
      const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
      expect(await fits()).toBe(true);
      await page.goto(ADMIN_URL + '/calendar');
      const queue = page.getByTestId('calendar-queue');
      const requests: string[] = [];
      page.on('request', (r) => {
        const url = new URL(r.url());
        if (
          r.method() === 'GET' &&
          url.pathname === '/api/calendar' &&
          url.searchParams.get('q') === term
        )
          requests.push(
            url.searchParams.get('queue') === 'true'
              ? 'queue-' + url.searchParams.get('page')
              : 'events'
          );
      });
      await search.fill(term);
      await expect.poll(() => requests.length).toBe(2);
      await expect(queue.locator('[data-testid^=calendar-item]')).toHaveCount(6);
      await expect(queue).toHaveAttribute('aria-busy', 'false');
      await page.getByTestId('calendar-queue-next').click();
      await expect(queue.locator('[data-testid^=calendar-item]')).toHaveCount(5);
      expect(requests.sort()).toEqual(['events', 'queue-1', 'queue-2']);
      expect(await fits()).toBe(true);
    } finally {
      for (const slug of created) await request.delete(api + '/' + slug, { headers });
    }
  }
);
