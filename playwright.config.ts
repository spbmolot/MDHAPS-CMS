import path from 'node:path';

import { defineConfig, devices } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './tests/e2e/env';

/**
 * End-to-end tests: the admin, the site and the API together in a browser.
 *
 * The servers are started from production builds (`pnpm build` first) and a
 * database with an admin (see tests/e2e/README.md). Locally, already running
 * servers — including dev servers — are reused.
 */

const browser = process.env.E2E_BROWSER || 'chromium';
if (browser !== 'chromium' && browser !== 'firefox' && browser !== 'webkit') {
  throw new Error('E2E_BROWSER must be chromium, firefox or webkit.');
}
const device = {
  chromium: devices['Desktop Chrome'],
  firefox: devices['Desktop Firefox'],
  webkit: devices['Desktop Safari'],
}[browser];

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 60_000,
  expect: { timeout: 15_000 },
  forbidOnly: !!process.env.CI,
  // A flaky end-to-end test is a bug to fix, not to retry
  retries: 0,
  workers: 1,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    // An already installed Chromium instead of `playwright install`
    launchOptions:
      browser === 'chromium' && process.env.E2E_CHROMIUM
        ? { executablePath: process.env.E2E_CHROMIUM }
        : {},
  },
  projects: [{ name: browser, use: device }],
  webServer: [
    {
      // Plugin host with the example plugins (tests/e2e/plugins.spec.ts)
      command: 'node dist/index.js',
      cwd: 'core/plugin-host',
      url: 'http://127.0.0.1:8030/health',
      reuseExistingServer: !process.env.CI,
      timeout: 30_000,
      env: {
        ...(process.env as Record<string, string>),
        NODE_ENV: 'test',
        PLUGINS_DIR: process.env.PLUGINS_DIR || path.join(__dirname, 'examples', 'plugins'),
      },
    },
    {
      command: 'python -m uvicorn app.main:app --host 127.0.0.1 --port 8020',
      cwd: 'core/api',
      url: `${API_URL}/api/health`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
    {
      command: 'pnpm exec next start -H 127.0.0.1 -p 3011',
      cwd: 'core/admin',
      url: `${ADMIN_URL}/login`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
    {
      command: 'pnpm exec next start -H 127.0.0.1 -p 3010',
      cwd: 'themes/default',
      url: SITE_URL,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
});
