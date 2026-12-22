// @ts-check
// Example MDHAPS plugin: meta tags for posts and a sitemap.
// Types: @mdhaps/plugin-api (packages/plugin-api); no dependencies needed.

/** @typedef {{ siteUrl: string, descriptionLength: number }} Settings */

const text = (value) => (typeof value === 'string' ? value.trim() : '')

const stripHtml = (html) =>
  text(html)
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim()

function summary(value, length) {
  if (value.length <= length) return value
  const cut = value.slice(0, length - 1)
  const space = cut.lastIndexOf(' ')
  return `${space > length / 2 ? cut.slice(0, space) : cut}…`
}

const escapeXml = (value) =>
  String(value).replace(/[<>&'"]/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', "'": '&apos;', '"': '&quot;' })[c])

/** @type {import('@mdhaps/plugin-api').PluginDefinition<Settings>} */
module.exports = {
  hooks: {
    // Fill in what the editor left empty; their own text is never replaced
    'content.beforeSave'(content, ctx) {
      if (content.contentType !== 'post') return
      const fields = { ...content.fields }
      if (!text(fields.meta_title)) fields.meta_title = text(fields.title)
      if (!text(fields.meta_description)) {
        const source = text(fields.excerpt) || stripHtml(fields.body ?? fields.content)
        fields.meta_description = summary(source, ctx.settings.descriptionLength)
      }
      return { fields }
    },
  },

  routes: [
    {
      method: 'GET',
      path: '/sitemap.xml',
      auth: 'public',
      async handler(_req, ctx) {
        const site = ctx.settings.siteUrl.replace(/\/+$/, '')
        const urls = [`${site}/`, `${site}/blog`].map((loc) => ({ loc, lastmod: null }))

        // Anonymous API calls see only published posts
        for (let page = 1; ; page++) {
          const response = await ctx.api.fetch(`/api/content/post?page=${page}&limit=100`)
          if (!response.ok) throw new Error(`content list: ${response.status}`)
          const data = await response.json()
          for (const post of data.items) {
            urls.push({ loc: `${site}/blog/${encodeURIComponent(post.slug)}`, lastmod: post.updated_at })
          }
          if (page >= data.pages) break
        }

        const body =
          '<?xml version="1.0" encoding="UTF-8"?>\n' +
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
          urls
            .map(({ loc, lastmod }) =>
              `  <url><loc>${escapeXml(loc)}</loc>${lastmod ? `<lastmod>${escapeXml(lastmod.slice(0, 10))}</lastmod>` : ''}</url>`,
            )
            .join('\n') +
          '\n</urlset>\n'

        return {
          headers: { 'Content-Type': 'application/xml; charset=utf-8', 'Cache-Control': 'public, max-age=300' },
          body,
        }
      },
    },
  ],
}
