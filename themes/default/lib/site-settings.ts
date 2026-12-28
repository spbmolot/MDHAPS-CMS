import 'server-only';
import { createServerConfig } from '@mdhaps/sdk/server';

/**
 * Theme settings as the API serves them from GET /api/settings/theme:
 * the admin's overrides where set, else the theme.json defaults. This is
 * presentation data only (site name, menus, footer) — the endpoint is
 * public by design, the theme site itself is its main consumer.
 */
export interface LinkItem {
  label: string;
  url: string;
}

export interface ThemeSettings {
  globalStyles?: unknown;
  theme: string;
  siteName: string | null;
  footerText: string | null;
  socialLinks: LinkItem[];
  menus: Record<string, LinkItem[]>;
}

const EMPTY: ThemeSettings = {
  theme: 'default',
  siteName: null,
  footerText: null,
  socialLinks: [],
  menus: {},
};

/**
 * Fetch the resolved theme settings. ISR-cached like everything else and
 * refreshed by the API's revalidation hook when the admin saves them
 * (the API revalidates all content tags on settings change).
 *
 * Fail-open by contract: any outage — network, 5xx, unexpected payload —
 * resolves to EMPTY, and the callers fall back to the hardcoded chrome.
 * The site must never go down because of a settings fetch.
 */
export async function getThemeSettings(): Promise<ThemeSettings> {
  const { apiUrl } = createServerConfig();
  try {
    const response = await fetch(`${apiUrl}/settings/theme`, {
      next: { revalidate: 60, tags: ['content'] },
    });
    if (!response.ok) return EMPTY;
    const data = await response.json();
    if (!data || typeof data !== 'object') return EMPTY;
    return {
      theme: typeof data.theme === 'string' ? data.theme : 'default',
      siteName: typeof data.siteName === 'string' ? data.siteName : null,
      globalStyles: data.globalStyles,
      footerText: typeof data.footerText === 'string' ? data.footerText : null,
      socialLinks: Array.isArray(data.socialLinks) ? data.socialLinks : [],
      menus: data.menus && typeof data.menus === 'object' ? data.menus : {},
    };
  } catch {
    return EMPTY;
  }
}
