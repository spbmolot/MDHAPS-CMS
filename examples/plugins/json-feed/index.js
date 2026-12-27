// @ts-check
/** @typedef {{siteUrl: string, title?: string, feedUrl?: string}} Settings */
/** @typedef {{id: string, slug: string, status: string, publishedAt: string | null, fieldsJson: Record<string, unknown> | null}} Post */

// ctx.api.fetch forwards the caller's token, including an administrator's.
const query = `{
  postList(status: "published", sort: "-published_at", limit: 20) {
    items { id slug status publishedAt fieldsJson }
  }
}`;

/** @type {Record<string, string>} */
const entities = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };

/** @param {unknown} value */
const text = (value) => (typeof value === 'string' ? value.replace(/\s+/g, ' ').trim() : '');

/** @param {string} html */
function decode(html) {
  return html.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (match, name) => {
    if (name[0] !== '#') return entities[name.toLowerCase()] ?? match;
    const code = /^#x/i.test(name) ? parseInt(name.slice(2), 16) : Number(name.slice(1));
    return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : match;
  });
}

const block =
  /<\/?(?:address|article|aside|blockquote|br|dd|div|dl|dt|figcaption|figure|footer|h[1-6]|header|hr|li|main|nav|ol|p|section|table|tbody|td|tfoot|th|thead|tr|ul)\b[^>]*>/gi;

// Only the rich text body is HTML; titles and excerpts are stored as plain text.
// Inline tags vanish, media becomes a space, block tags break the line and <pre> keeps its line breaks and indentation.
/** @param {unknown} value */
function plain(value) {
  if (typeof value !== 'string') return '';
  return value
    .replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, '')
    .split(/(<pre\b[^>]*>[\s\S]*?<\/pre\s*>)/gi)
    .map((part, index) =>
      index % 2
        ? decode(part.replace(/<[^>]*>/g, '')).replace(/^\n+|\s+$/g, '')
        : decode(
            part
              .replace(/\s+/g, ' ')
              .replace(block, '\n')
              .replace(/<(?:img|picture|video|audio|iframe|svg|object|embed)\b[^>]*>/gi, ' ')
              .replace(/<[^>]*>/g, '')
          )
            .replace(/ {2,}/g, ' ')
            .replace(/ *\n[ \n]*/g, '\n')
            .trim()
    )
    .filter(Boolean)
    .join('\n');
}

/** @param {unknown} value */
function publicUrl(value) {
  const url = typeof value === 'string' ? URL.parse(value.trim()) : null;
  if (
    !url ||
    !['http:', 'https:'].includes(url.protocol) ||
    url.username ||
    url.password ||
    url.href.includes('?') ||
    url.href.includes('#')
  ) {
    return null;
  }
  return url.href;
}

/** @param {string} site @param {Post} post */
function item(site, post) {
  const fields = post.fieldsJson ?? {};
  const url = `${site}/blog/${encodeURIComponent(post.slug)}`;
  const title = text(fields.title) || post.slug;
  const summary = text(fields.excerpt);
  // SQLite returns UTC timestamps without a zone.
  const stamp = post.publishedAt;
  const date = stamp && new Date(/Z$|[+-]\d\d:\d\d$/.test(stamp) ? stamp : stamp + 'Z');
  return {
    id: post.id || url,
    url,
    title,
    content_text: plain(fields.body) || summary || title,
    ...(summary && { summary }),
    ...(date && Number.isFinite(date.getTime()) && { date_published: date.toISOString() }),
  };
}

/** @type {import('../../../packages/plugin-api/src').PluginDefinition<Settings>} */
module.exports = {
  routes: [
    {
      method: 'GET',
      path: '/feed.json',
      auth: 'public',
      async handler(_req, ctx) {
        const home = publicUrl(ctx.settings.siteUrl);
        if (!home) {
          return { status: 503, body: 'Configure a public HTTP(S) site URL for JSON Feed.' };
        }
        const feedUrl = ctx.settings.feedUrl?.trim() ? publicUrl(ctx.settings.feedUrl) : undefined;
        if (feedUrl === null) {
          return { status: 503, body: 'Feed URL must be a public HTTP(S) address or empty.' };
        }
        const site = home.replace(/\/+$/, '');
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
            'Content-Type': 'application/feed+json; charset=utf-8',
            'Cache-Control': 'no-store',
          },
          body: JSON.stringify({
            version: 'https://jsonfeed.org/version/1.1',
            title: text(ctx.settings.title) || 'Latest posts',
            home_page_url: `${site}/blog`,
            ...(feedUrl && { feed_url: feedUrl }),
            items: posts
              .filter((post) => post.status === 'published')
              .map((post) => item(site, post)),
          }),
        };
      },
    },
  ],
};
