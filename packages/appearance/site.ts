import { connectAccentProfile } from './profile';

const api = (process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8020')
  .replace(/\/+$/, '')
  .replace(/\/api$/, '');

// Public themes may access only the session's appearance preferences. Never request account
// details, refresh a token or redirect a reader to the admin login.
export function connectSiteAccent() {
  return connectAccentProfile((path, init) =>
    fetch(api + path, {
      ...init,
      credentials: 'include',
      headers: { ...init.headers, 'X-MDHAPS-Session': '1' },
      cache: 'no-store',
    })
  );
}
