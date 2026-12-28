import { publicLanguages, type Locale } from './config';

export async function readLanguages(apiUrl: string, fallback: Locale, revalidate = false) {
  try {
    const options: RequestInit & { next?: { revalidate: number; tags: string[] } } = revalidate
      ? { next: { revalidate: 60, tags: ['content'] } }
      : { cache: 'no-store', signal: AbortSignal.timeout(1200) };
    const response = await fetch(apiUrl + '/i18n/locales', options);
    if (response.ok) return publicLanguages(await response.json(), fallback);
  } catch {
    // Keep a usable primary route even while the API is starting.
  }
  return publicLanguages([], fallback);
}
