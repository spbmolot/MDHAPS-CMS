// @ts-check
/** @typedef {{siteUrl: string, title?: string, author?: string, feedUrl?: string}} Settings */
/** @typedef {{id: string, slug: string, status: string, title: string | null, publishedAt: string | null, updatedAt: string | null}} Post */

// ctx.api.fetch forwards the caller's token, including an administrator's.
const query = `{
  postList(status: "published", sort: "-published_at", limit: 20) {
    items { id slug status title publishedAt updatedAt }
  }
}`;

/** @param {string} text */
function xml(text) {
  return text
    .replace(/[^\t\n\r\u0020-\uD7FF\uE000-\uFFFD\u{10000}-\u{10FFFF}]/gu, '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

/** @param {string | undefined} value */
function publicUrl(value) {
  const url = value ? URL.parse(value) : null;
  if (!url || !['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
    return null;
  }
  return url;
}

/** @param {string | null} stamp */
function date(stamp) {
  if (!stamp) return null;
  // SQLite returns UTC timestamps without a zone.
  const value = new Date(/Z$|[+-]\d\d:\d\d$/.test(stamp) ? stamp : stamp + 'Z');
  return Number.isFinite(value.getTime()) ? value : null;
}

/** @param {string} site @param {Post} post */
function entry(site, post) {
  const link = xml(`${site}/blog/${encodeURIComponent(post.slug)}`);
  const published = date(post.publishedAt);
  const updated = date(post.updatedAt) ?? published ?? new Date(0);
  return {
    updated,
    body: `<entry>
<title>${xml(post.title ?? '').trim() || xml(post.slug)}</title>
<link rel="alternate" href="${link}"/>
<id>urn:uuid:${xml(post.id).toLowerCase()}</id>
<updated>${updated.toISOString()}</updated>
${published ? `<published>${published.toISOString()}</published>` : ''}
</entry>`,
  };
}

/** @type {import('../../../packages/plugin-api/src').PluginDefinition<Settings>} */
module.exports = {
  routes: [
    {
      method: 'GET',
      path: '/feed.xml',
      auth: 'public',
      async handler(_req, ctx) {
        const url = publicUrl(ctx.settings.siteUrl);
        if (!url || url.href.includes('?') || url.href.includes('#')) {
          return { status: 503, body: 'Configure a public HTTP(S) site URL for Atom.' };
        }
        const site = url.href.replace(/\/+$/, '');
        const title = xml(ctx.settings.title || '').trim() || 'Latest posts';
        const author = xml(ctx.settings.author || '').trim() || title;
        const self = publicUrl(ctx.settings.feedUrl);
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
        const entries = posts
          .filter((post) => post.status === 'published')
          .map((post) => entry(site, post));
        const updated = entries.length
          ? new Date(Math.max(...entries.map((item) => item.updated.getTime())))
          : new Date();
        return {
          headers: {
            'Content-Type': 'application/atom+xml; charset=utf-8',
            'Cache-Control': 'no-store',
          },
          body: `<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<title>${title}</title>
<id>${xml(site)}/blog</id>
<updated>${updated.toISOString()}</updated>
<author><name>${author}</name></author>
<link rel="alternate" href="${xml(site)}/blog"/>
${self ? `<link rel="self" type="application/atom+xml" href="${xml(self.href)}"/>\n` : ''}${entries
            .map((item) => item.body)
            .join('\n')}
</feed>\n`,
        };
      },
    },
  ],
};
