// Where the servers under test listen, and the admin to log in with
export const API_URL = process.env.E2E_API_URL || 'http://127.0.0.1:8020';
export const ADMIN_URL = process.env.E2E_ADMIN_URL || 'http://127.0.0.1:3011';
export const SITE_URL = process.env.E2E_SITE_URL || 'http://127.0.0.1:3010';
export const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL?.trim() || '';
export const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD || '';

// Playwright loads this module in the config and during discovery, before any worker starts.
if (process.env.TEST_WORKER_INDEX !== undefined && (!ADMIN_EMAIL || !ADMIN_PASSWORD.trim())) {
  throw new Error(
    'Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD for the isolated E2E administrator before running browser tests.'
  );
}
