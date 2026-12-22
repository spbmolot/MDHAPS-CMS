/** @type {import('next').NextConfig} */

// Set ADMIN_BASE_PATH=/admin at build time to serve the admin under example.com/admin
const basePath = process.env.ADMIN_BASE_PATH || '';

const nextConfig = {
  // eslint-disable-next-line @typescript-eslint/no-var-requires -- This configuration uses CommonJS.
  outputFileTracingRoot: require('node:path').resolve(__dirname, '../..'),
  basePath,
  env: { NEXT_PUBLIC_BASE_PATH: basePath },
  transpilePackages: ['@mdhaps/sdk'],
};

module.exports = nextConfig;
