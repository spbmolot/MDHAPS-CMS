// @ts-check
/** @typedef {{siteUrl: string, publisher?: string, defaultLocale?: string}} Settings */

/** @param {unknown} value */
const text = (value) => (typeof value === 'string' ? value.trim() : '');

// SQLite returns UTC timestamps without a zone.
/** @param {unknown} value */
function isoDate(value) {
  const stamp = text(value);
  const date = stamp && new Date(/Z$|[+-]\d\d:\d\d$/.test(stamp) ? stamp : stamp + 'Z');
  return date && Number.isFinite(date.getTime()) ? date.toISOString() : undefined;
}

/** @param {unknown} value @param {string} site */
function absoluteUrl(value, site) {
  const url = text(value) && URL.parse(text(value), site + '/');
  return url && ['http:', 'https:'].includes(url.protocol) ? url.href : undefined;
}

/** @param {number} status @param {string} message */
const failure = (status, message) => ({
  status,
  headers: { 'Cache-Control': 'no-store' },
  body: { error: message },
});

/** @type {import('../../../packages/plugin-api/src').PluginDefinition<Settings>} */
module.exports = {
  routes: [
    {
      method: 'GET',
      path: '/post/:slug',
      auth: 'public',
      async handler(req, ctx) {
        const url = URL.parse(text(ctx.settings.siteUrl));
        if (
          !url ||
          !['http:', 'https:'].includes(url.protocol) ||
          url.username ||
          url.password ||
          url.href.includes('?') ||
          url.href.includes('#')
        ) {
          return failure(503, 'Configure a public HTTP(S) site URL for JSON-LD.');
        }
        const site = url.href.replace(/\/+$/, '');
        const slug = encodeURIComponent(req.params.slug);
        const locale = text(req.query.locale);
        if (locale && !/^[a-z]{2}$/.test(locale)) {
          return failure(400, 'locale must be a two-letter language code.');
        }

        const response = await ctx.api.fetch(`/api/content/post/${slug}`);
        if (response.status === 404) return failure(404, 'Not found');
        const post = response.ok ? await response.json() : null;
        if (!post || typeof post !== 'object' || typeof post.slug !== 'string') {
          return failure(502, 'Unable to load the post.');
        }
        // ctx.api.fetch forwards the caller's token, and an editor's token can read drafts.
        if (post.status !== 'published') return failure(404, 'Not found');

        const fields = { ...post.fields };
        const defaultLocale = text(ctx.settings.defaultLocale) || 'en';
        let language = locale && defaultLocale;
        // The site also overlays a translation saved for the default language.
        if (locale) {
          const translated = await ctx.api.fetch(
            `/api/i18n/content/post/${slug}/translations/${locale}`
          );
          const translation = translated.ok ? await translated.json() : null;
          // Without a published translation the site shows the original text.
          if (translation?.status === 'published') {
            language = locale;
            for (const [name, value] of Object.entries(translation.fields ?? {})) {
              if (text(value)) fields[name] = value;
            }
          }
        }

        const page = `${site}${locale && locale !== defaultLocale ? `/${locale}` : ''}/blog/${encodeURIComponent(post.slug)}`;
        const image = absoluteUrl(fields.featured_image, site);
        const body = {
          '@context': 'https://schema.org',
          '@type': 'Article',
          mainEntityOfPage: { '@type': 'WebPage', '@id': page },
          url: page,
          headline: text(fields.title) || post.slug,
          description: text(fields.excerpt) || undefined,
          image: image && [image],
          datePublished: isoDate(post.published_at),
          dateModified: isoDate(post.updated_at),
          inLanguage: language || undefined,
          author: text(fields.author)
            ? { '@type': 'Person', name: text(fields.author) }
            : undefined,
          publisher: text(ctx.settings.publisher)
            ? { '@type': 'Organization', name: text(ctx.settings.publisher) }
            : undefined,
        };
        return {
          headers: {
            'Content-Type': 'application/ld+json; charset=utf-8',
            'Cache-Control': 'no-store',
          },
          // The text can be placed inside <script type="application/ld+json"> as it is.
          body: JSON.stringify(body).replace(
            /[<>&\u2028\u2029]/g,
            (char) => `\\u${char.charCodeAt(0).toString(16).padStart(4, '0')}`
          ),
        };
      },
    },
  ],
};
