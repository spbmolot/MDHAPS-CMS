import { expect, test as base } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL } from './env';

const session = API_URL + '/api/auth/session';
export const endpoint = session + '/appearance';
const headers = { Origin: new URL(ADMIN_URL).origin, 'X-MDHAPS-Session': '1' };

interface Preferences {
  accent_color: string | null;
  locale: string | null;
  theme: 'light' | 'dark' | null;
}

export const initial = '#314159';

// An independent cookie jar lets the test verify persisted values and restore
// the whole profile even after the browser under test has signed out.
export const test = base.extend<{
  preferences: () => Promise<Preferences>;
  profileColor: () => Promise<string | null>;
}>({
  preferences: async ({ request }, use) => {
    const signedIn = await request.post(session + '/login', {
      headers,
      data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
    });
    expect(signedIn.ok()).toBeTruthy();
    try {
      const profile = await request.get(endpoint, { headers });
      expect(profile.ok()).toBeTruthy();
      const original = await profile.json();
      expect(original.profile_key).toBeTruthy();
      const set = async (changes: Preferences) => {
        const response = await request.patch(endpoint, {
          headers,
          data: { profile_key: original.profile_key, ...changes },
        });
        expect(response.ok()).toBeTruthy();
      };
      try {
        await set({ accent_color: initial, theme: null, locale: null });
        await use(async () => {
          const me = await request.get(API_URL + '/api/auth/me', { headers });
          expect(me.ok()).toBeTruthy();
          const { accent_color, theme, locale } = await me.json();
          return { accent_color, theme, locale };
        });
      } finally {
        await set(original);
      }
    } finally {
      await request.post(session + '/logout', { headers });
    }
  },
  profileColor: async ({ preferences }, use) => {
    await use(async () => (await preferences()).accent_color);
  },
});
