import { expect, type Page, type Request } from '@playwright/test';

// WebKit rejects new fetches as soon as a document starts unloading. A forced
// goto/reload can otherwise interrupt Next while it queues visible Link segments.
// Keep every error and wait only for the current origin's speculative requests.
export function watchPrefetch(page: Page, errors: string[]) {
  if (page.context().browser()?.browserType().name() !== 'webkit') return async () => {};
  const pending = new Set<Request>();
  let started = 0;
  page.on('request', (request) => {
    const url = new URL(request.url());
    const headers = request.headers();
    if (
      request.method() === 'GET' &&
      url.origin === new URL(page.url()).origin &&
      url.searchParams.has('_rsc') &&
      headers.rsc === '1' &&
      headers['next-router-prefetch'] === '1'
    ) {
      pending.add(request);
      started++;
    }
  });
  page.on('requestfinished', (request) => pending.delete(request));
  page.on('requestfailed', (request) => {
    if (pending.delete(request)) {
      errors.push(
        'Prefetch failed: ' + new URL(request.url()).pathname + ' ' + request.failure()?.errorText
      );
    }
  });
  page.on('response', (response) => {
    if (pending.has(response.request()) && response.status() >= 400) {
      errors.push('Prefetch HTTP ' + response.status() + ': ' + new URL(response.url()).pathname);
    }
  });
  return async () => {
    if (page.url() === 'about:blank') return;
    await expect
      .poll(
        async () => {
          const generation = started;
          // Next discovers links via IntersectionObserver and can start a new
          // batch when previous segment requests finish. Observe a full paint.
          await page.evaluate(
            () =>
              new Promise<void>((resolve) => {
                requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
              })
          );
          return pending.size === 0 && generation === started;
        },
        { message: 'Next prefetch queue should settle before leaving the page', timeout: 15_000 }
      )
      .toBe(true);
  };
}
