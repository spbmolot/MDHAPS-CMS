// @ts-check
/** @typedef {{siteUrl: string, title?: string}} Settings */
/** @typedef {{slug: string, status: string, title: string | null, publishedAt: string | null}} Post */

// ctx.api.fetch forwards the caller's token, including an administrator's.
const query = `{
  postList(status: "published", sort: "-published_at", limit: 20) {
    items { slug status title publishedAt }
  }
}`;

/** @param {string} text */
function xml(text) {
  return text
    .replace(/[^\t\n\r\u0020-\uD7FF\uE000-\uFFFD\u{10000}-\u{10FFFF}]/gu, '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;');
}

/** @param {string} site @param {Post} post */
function item(site, post) {
  const link = xml(`${site}/blog/${encodeURIComponent(post.slug)}`);
  // SQLite returns UTC timestamps without a zone.
  const stamp = post.publishedAt;
  const date = stamp && new Date(/Z$|[+-]\d\d:\d\d$/.test(stamp) ? stamp : stamp + 'Z');
  return `<item>
<title>${xml(post.title ?? '').trim() || xml(post.slug)}</title>
<link>${link}</link>
<guid isPermaLink="true">${link}</guid>
${date && Number.isFinite(date.getTime()) ? `<pubDate>${date.toUTCString()}</pubDate>` : ''}
</item>`;
}

/** @type {import('../../../packages/plugin-api/src').PluginDefinition<Settings>} */
module.exports = {
  routes: [
    {
      method: 'GET',
      path: '/feed.xml',
      auth: 'public',
      async handler(_req, ctx) {
        const url = URL.parse(ctx.settings.siteUrl);
        if (
          !url ||
          !['http:', 'https:'].includes(url.protocol) ||
          url.username ||
          url.password ||
          url.href.includes('?') ||
          url.href.includes('#')
        ) {
          return { status: 503, body: 'Configure a public HTTP(S) site URL for RSS.' };
        }
        const site = url.href.replace(/\/+$/, '');
        const title = xml(ctx.settings.title || '').trim() || 'Latest posts';
        const response = await ctx.api.fetch('/api/graphql', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query }),
        });
        const result = response.ok ? await response.json() : null;
        /** @type {Post[]} */
        const posts = result?.data?.postList?.items;
        if (result?.errors?.length || !Array.isArray(posts)) {
          return { status: 502, body: 'Unable to load posts.' };
        }
        return {
          headers: {
            'Content-Type': 'application/rss+xml; charset=utf-8',
            'Cache-Control': 'no-store',
          },
          body: `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
<title>${title}</title>
<link>${xml(site)}/blog</link>
<description>Latest published posts from ${title}</description>
${posts
  .filter((post) => post.status === 'published')
  .map((post) => item(site, post))
  .join('\n')}
</channel>
</rss>\n`,
        };
      },
    },
  ],
};
