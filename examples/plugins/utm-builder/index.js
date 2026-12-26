'use strict';

function invalid(message) {
  return { body: { error: { code: 'bad_request', message } } };
}

function build({ body }) {
  const address = body?.url;
  if (
    typeof address !== 'string' ||
    address.length > 8192 ||
    !/^https?:\/\/[^\s/\\?#]/i.test(address) ||
    /[\s\\]/.test(address) ||
    !URL.canParse(address)
  ) {
    return invalid('Enter a valid HTTP or HTTPS URL.');
  }
  const url = new URL(address);
  if (url.username || url.password) return invalid('Remove credentials from the URL.');

  const tags = new URLSearchParams();
  for (const key of ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content']) {
    const value = body[key];
    if (value === undefined) continue;
    if (typeof value !== 'string' || value.length > 512) return invalid('Invalid UTM value.');
    if (value.trim()) tags.set(key, value.trim());
  }
  if (!tags.size) return invalid('Enter at least one UTM value.');

  // Keep the original encoding and order of unrelated query parameters.
  const hash = address.indexOf('#');
  const fragment = hash < 0 ? '' : address.slice(hash);
  const target = hash < 0 ? address : address.slice(0, hash);
  const question = target.indexOf('?');
  const base = question < 0 ? target : target.slice(0, question);
  const query = question < 0 ? '' : target.slice(question + 1);
  const keep = (query ? query.split('&') : []).filter((pair) => {
    const [key] = new URLSearchParams('?' + pair).keys();
    return !tags.has(key);
  });
  return { body: { url: base + '?' + [...keep, tags.toString()].join('&') + fragment } };
}

/** @type {import('@mdhaps/plugin-api').PluginDefinition} */
module.exports = {
  routes: [{ method: 'POST', path: '/build', auth: 'editor', handler: build }],
};
