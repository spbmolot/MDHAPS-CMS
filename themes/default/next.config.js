/** @type {import('next').NextConfig} */

// Uploaded files (/uploads/...) and comments
// are served by the API. Behind nginx those requests never reach the theme;
// when the theme and the API run on different ports (development, tests) the
// theme passes them on.
const apiOrigin = (
  process.env.MDHAPS_API_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  'http://localhost:8020'
)
  .replace(/\/+$/, '')
  .replace(/\/api$/, '');

const nextConfig = {
  // Keep the server's original origin for local rewrites. NextURL turns
  // loopback IPs into localhost, forcing Next to proxy a request to itself.
  skipProxyUrlNormalize: true,
  // Keep the 60-second shared cache for published pages. A longer expiry
  // also lets browsers serve old translations while revalidating.
  expireTime: 60,
  cacheHandler: require.resolve('./published-cache.cjs'),
  // eslint-disable-next-line @typescript-eslint/no-var-requires -- This configuration uses CommonJS.
  outputFileTracingRoot: require('node:path').resolve(__dirname, '../..'),
  transpilePackages: ['@mdhaps/sdk'],
  // typedRoutes is intentionally off: locale-prefixed hrefs are built
  // dynamically (/ru/blog/x vs /blog/x) and cannot be verified statically.
  async rewrites() {
    return apiOrigin
      ? [
          { source: '/uploads/:path*', destination: `${apiOrigin}/uploads/:path*` },
          {
            source: '/api/comments/post/:slug',
            destination: `${apiOrigin}/api/comments/post/:slug`,
          },
        ]
      : [];
  },
};

module.exports = nextConfig;
