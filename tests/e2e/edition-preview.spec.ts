import { expect, test } from '@playwright/test';
import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('an editor can compare the published post and a saved revision at all three widths', async ({
  page,
  request,
}) => {
  test.setTimeout(90_000);
  const headers = await apiHeaders(request);
  const slug = 'compare-edition-' + Date.now();
  const original = 'Published copy ' + slug;
  const revised = 'Pending copy ' + slug;
  const api = API_URL + '/api/content/post';
  const edition = API_URL + '/api/editorial/post/' + slug;
  const fields = { title: original, body: '<p>Current</p>' };
  const saved = await request.post(api, { headers, data: { slug, status: 'published', fields } });
  expect(saved.status(), await saved.text()).toBe(201);
  try {
    const version = await request.post(edition, {
      headers,
      data: {
        action: 'save',
        expected_lock: null,
        expected_id: null,
        base_version: (await saved.json()).version,
        fields: { ...fields, title: revised },
      },
    });
    expect(version.ok(), await version.text()).toBeTruthy();
    await login(page);
    await page.goto(ADMIN_URL + '/content/work?type=post&slug=' + slug);
    const button = page.getByTestId('compare-edition');
    await button.click();
    const comparison = page.getByTestId('edition-comparison');
    await expect(comparison).toBeVisible();
    await expect(comparison.locator('del')).toContainText(original);
    await expect(comparison.locator('ins')).toContainText(revised);
    const frames = comparison.locator('iframe');
    await expect(frames).toHaveCount(2);
    await expect(frames.nth(0)).not.toHaveAttribute('src', /preview_token/);
    await expect(frames.nth(1)).toHaveAttribute('src', /preview_token/);
    for (const [device, width] of [
      ['phone', 390],
      ['tablet', 768],
      ['desktop', 1280],
    ] as const) {
      await comparison.getByTestId('compare-' + device).click();
      for (let index = 0; index < 2; index++) {
        const frame = frames.nth(index);
        await expect(frame).toHaveCSS('width', width + 'px');
        const heading = frame
          .contentFrame()
          .getByRole('heading', { name: index === 0 ? original : revised, exact: true });
        await expect(heading).toBeVisible();
      }
    }
    await page.setViewportSize({ width: 390, height: 844 });
    await comparison.getByTestId('compare-phone').click();
    expect(await comparison.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBeTruthy();
    await page.keyboard.press('Escape');
    await expect(comparison).toHaveCount(0);
    await expect(button).toBeEnabled();
    expect((await (await request.get(api + '/' + slug)).json()).fields.title).toBe(original);
  } finally {
    await request.delete(api + '/' + slug, { headers });
  }
});
