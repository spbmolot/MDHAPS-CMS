import { randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { createServer } from 'node:http';

import type { Browser, Page } from '@playwright/test';

export const foreignOrigin = 'http://foreign.test';

// Only the initiator is synthetic. Let the browser choose the Origin and Cookie
// headers for a real navigation, including form posts that need no preflight.
export async function foreignSender(page: Page) {
  const source = foreignOrigin + '/start';
  await page.route(foreignOrigin + '/**', (route) =>
    route.fulfill({
      contentType: 'text/html',
      body: '<a>open</a><form method="post"><button>send</button></form>',
    })
  );
  return async (url: string, method: 'GET' | 'POST') => {
    await page.goto(source);
    await page.evaluate((target) => {
      document.querySelector('a')!.href = target;
      document.querySelector('form')!.action = target;
    }, url);
    const [response] = await Promise.all([
      page.waitForResponse(
        (r) =>
          r.request().isNavigationRequest() && r.request().method() === method && r.url() === url
      ),
      page.locator(method === 'POST' ? 'button' : 'a').click(),
    ]);
    return response;
  };
}

// Native cookie stores can add cookies after Playwright captures request headers.
// Observe receipt on a disposable loopback port and retain only presence flags.
// The server never returns or logs cookie contents.
export async function cookieDelivery(
  page: Page,
  send: Awaited<ReturnType<typeof foreignSender>>,
  sessionName?: string
) {
  const prefix = '/' + randomUUID();
  const seen = new Map<string, Record<string, boolean>>();
  const server = createServer((req, res) => {
    res.setHeader('Cache-Control', 'no-store');
    if (!sessionName && req.url === prefix + '/set') {
      res.setHeader('Set-Cookie', [
        'strict=sample; Path=/; HttpOnly; SameSite=Strict',
        'lax=sample; Path=/; HttpOnly; SameSite=Lax',
      ]);
    }
    for (const phase of ['sameSite', 'crossGet', 'crossPost']) {
      if (req.url !== prefix + '/' + phase) continue;
      const names = (req.headers.cookie || '').split(/;\s*/).map((p) => p.split('=')[0]);
      seen.set(
        phase,
        sessionName
          ? { session: names.includes(sessionName) }
          : { strict: names.includes('strict'), lax: names.includes('lax') }
      );
    }
    res.setHeader('Content-Type', 'text/plain');
    res.end('ok');
  });
  try {
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    const address = server.address();
    if (!address || typeof address === 'string') throw new Error('Expected a loopback HTTP server');
    const base = 'http://127.0.0.1:' + address.port + prefix;
    await page.goto(base + '/set');
    await page.goto(base + '/sameSite');
    await send(base + '/crossGet', 'GET');
    await send(base + '/crossPost', 'POST');
    return Object.fromEntries(seen);
  } finally {
    server.closeAllConnections();
    server.close();
  }
}

// Control cookies live in their own context and never share state with a CMS.
export async function cookieControl(browser: Browser) {
  const context = await browser.newContext();
  try {
    const page = await context.newPage();
    const delivery = await cookieDelivery(page, await foreignSender(page));
    const cookies = await context.cookies();
    const flags = (name: string) => {
      const cookie = cookies.find((c) => c.name === name);
      return { sameSite: cookie?.sameSite, httpOnly: cookie?.httpOnly };
    };
    return { strict: flags('strict'), lax: flags('lax'), ...delivery };
  } finally {
    await context.close();
  }
}

export const expectedControl = {
  strict: { sameSite: 'Strict', httpOnly: true },
  lax: { sameSite: 'Lax', httpOnly: true },
  sameSite: { strict: true, lax: true },
  crossGet: { strict: false, lax: true },
  crossPost: { strict: false, lax: false },
};
