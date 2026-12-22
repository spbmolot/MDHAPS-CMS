// In production the reverse proxy handles /uploads. Local previews read media
// from the content API, which can differ from the profile API in Studio.
const apiOrigin = (
  process.env.MDHAPS_API_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  'http://localhost:8020'
)
  .replace(/\/+$/, '')
  .replace(/\/api$/, '');

/** @type {import('next').NextConfig} */
module.exports = {
  // eslint-disable-next-line @typescript-eslint/no-var-requires -- This configuration uses CommonJS.
  outputFileTracingRoot: require('node:path').resolve(__dirname, '../..'),
  async rewrites() {
    return apiOrigin
      ? [{ source: '/uploads/:path*', destination: `${apiOrigin}/uploads/:path*` }]
      : [];
  },
};
