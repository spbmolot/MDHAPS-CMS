// node tests/compatibility/browser_cookie_check.mjs webkit
// This engine check is deliberately independent of MDHAPS and its test server.
import { isDeepStrictEqual } from 'node:util';

import { chromium, firefox, webkit } from '@playwright/test';

import { cookieControl, expectedControl } from '../e2e/cookie-control.ts';

const engine = process.argv[2];
const types = { chromium, firefox, webkit };
if (!Object.hasOwn(types, engine)) throw new Error('Choose chromium, firefox or webkit');
const browser = await types[engine].launch();
try {
  const observed = await cookieControl(browser);
  const supported = isDeepStrictEqual(observed, expectedControl);
  console.log(JSON.stringify({ engine, version: browser.version(), observed, supported }));
  if (!supported) process.exitCode = 1;
} finally {
  await browser.close();
}
