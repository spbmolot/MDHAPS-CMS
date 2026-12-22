/** Keep dev admin links on the API's loopback host so session cookies stay first-party. */
export const adminUrl =
  process.env.NEXT_PUBLIC_ADMIN_URL ||
  (process.env.NODE_ENV === 'development' &&
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, '') === 'http://127.0.0.1:8020'
    ? 'http://127.0.0.1:3011'
    : 'http://localhost:3011');
