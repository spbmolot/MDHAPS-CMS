// @ts-check
/** @typedef {{siteUrl?: string, key?: string, endpoint?: string}} Settings */
/** @typedef {import('../../../packages/plugin-api/src').ContentRecord} ContentRecord */
/** @typedef {import('../../../packages/plugin-api/src').PluginContext<Settings>} Context */

const REPEAT_MS = 10_000;
/** A save that publishes fires both content.updated and content.published. */
/** @type {Map<string, {state: 'live' | 'gone', time: number}>} */
const sent = new Map();

/** @param {unknown} value @param {boolean} [bare] no query or fragment */
function httpUrl(value, bare) {
  const url = typeof value === 'string' ? URL.parse(value.trim()) : null;
  if (!url || !['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
    return null;
  }
  return bare && (url.href.includes('?') || url.href.includes('#')) ? null : url;
}

/** @param {Settings} settings */
function target(settings) {
  const site = httpUrl(settings.siteUrl, true);
  const endpoint = httpUrl(settings.endpoint);
  const key = typeof settings.key === 'string' ? settings.key.trim() : '';
  if (!site || !endpoint || !/^[A-Za-z0-9-]{8,128}$/.test(key)) return null;
  return { site: site.href.replace(/\/+$/, ''), host: site.host, endpoint: endpoint.href, key };
}

/** @param {'live' | 'gone'} state @param {ContentRecord} content @param {Context} ctx */
async function notify(state, content, ctx) {
  // A save can rename a post and unpublish it: only the old address was ever public.
  const slug = (state === 'gone' && content.previous_slug) || content.slug;
  if (content.content_type_id !== 'post' || typeof slug !== 'string' || !slug) return;
  const to = target(ctx.settings);
  if (!to) return;

  const url = `${to.site}/blog/${encodeURIComponent(slug)}`;
  const now = Date.now();
  for (const [key, last] of sent) if (now - last.time >= REPEAT_MS) sent.delete(key);
  const last = sent.get(url);
  if (last?.state === state) return;
  sent.set(url, { state, time: now });

  try {
    const response = await fetch(to.endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
      body: JSON.stringify({ host: to.host, key: to.key, urlList: [url] }),
      redirect: 'error',
      signal: AbortSignal.timeout(4000),
    });
    if (!response.ok) throw new Error(`IndexNow answered ${response.status}`);
  } catch (error) {
    if (last) sent.set(url, last);
    else sent.delete(url);
    throw error;
  }
}

/** @type {import('../../../packages/plugin-api/src').PluginDefinition<Settings>} */
module.exports = {
  hooks: {
    'content.published': (content, ctx) => notify('live', content, ctx),
    'content.updated': (content, ctx) =>
      content.status === 'published' ? notify('live', content, ctx) : undefined,
    'content.unpublished': (content, ctx) => notify('gone', content, ctx),
    'content.deleted': (content, ctx) =>
      content.status === 'published' ? notify('gone', content, ctx) : undefined,
  },
  routes: [
    {
      // For a proxy rule that serves https://<site>/<key>.txt
      method: 'GET',
      path: '/key.txt',
      auth: 'public',
      handler(_req, ctx) {
        const to = target(ctx.settings);
        if (!to) return { status: 404, body: 'IndexNow is not configured.' };
        return { headers: { 'Cache-Control': 'no-store' }, body: to.key };
      },
    },
  ],
};
