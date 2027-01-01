// Next has a public cacheHandler option, but its default disk store is internal.
// Keep the built-in ISR and tag implementation. A Next upgrade must pass the
// publication checks (a 404 cannot hide a newly published page or post).
// eslint-disable-next-line @typescript-eslint/no-var-requires
const FileSystemCache = require('next/dist/server/lib/incremental-cache/file-system-cache').default;

function missingPage(value) {
  return value?.kind === 'APP_PAGE' && value.status === 404;
}

module.exports = class PublishedCache extends FileSystemCache {
  async get(...args) {
    const entry = await super.get(...args);
    return missingPage(entry?.value) ? null : entry;
  }

  async set(key, data, context) {
    // Next omits its normal 2 MiB fetch limit for custom handlers. We still
    // use its disk store, so retain the same limit without logging URLs.
    if (
      context.fetchCache &&
      !context.isImplicitBuildTimeCache &&
      JSON.stringify(data).length > 2 * 1024 * 1024
    ) {
      return;
    }
    if (missingPage(data)) {
      // Replace an old positive entry after withdrawal. The 404 itself must
      // never be reused by either the origin or a downstream cache.
      data.headers = { ...data.headers, 'cache-control': 'private, no-store' };
    }
    return super.set(key, data, context);
  }
};
