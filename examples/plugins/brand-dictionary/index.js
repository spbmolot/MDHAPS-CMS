'use strict';

function failure(code, message) {
  return { body: { error: { code, message } } };
}

function check(req, ctx) {
  const { fields } = req.body || {};
  if (!fields || typeof fields !== 'object' || Array.isArray(fields)) {
    return failure('bad_request', 'Expected text fields.');
  }
  const entries = Object.entries(fields);
  let size = 0;
  for (const [path, text] of entries) {
    if (typeof text !== 'string' || !path || path.length > 512) {
      return failure('bad_request', 'Expected text fields.');
    }
    size += text.length;
  }
  if (!size || size > 100000 || entries.length > 500) {
    return failure('bad_request', 'Check 1–100000 characters in up to 500 fields.');
  }

  const { rules } = ctx.settings;
  if (typeof rules !== 'string' || !rules.trim() || rules.length > 27000) {
    return failure('settings', 'Configure the brand dictionary: unwanted => preferred.');
  }
  const terms = [];
  for (const [index, line] of rules.split('\n').entries()) {
    if (!line.trim()) continue;
    const [term, preferred, extra] = line.split('=>').map((part) => part.trim());
    if (
      !term ||
      !preferred ||
      extra !== undefined ||
      term.length > 128 ||
      preferred.length > 128 ||
      term === preferred ||
      terms.some(({ exact }) => exact.test(term))
    ) {
      return failure('settings', 'Invalid or duplicate brand rule on line ' + (index + 1) + '.');
    }
    if (terms.length >= 100) return failure('settings', 'Use at most 100 brand rules.');
    const literal = term.replace(/[.*+?^$}{()|[\]\\]/g, '\\$&');
    terms.push({ literal, preferred, exact: new RegExp('^' + literal + '$', 'iu') });
  }

  const suggestions = [];
  for (const { literal, preferred } of terms) {
    const pattern = new RegExp(
      '(?<![\\p{L}\\p{M}\\p{N}_])' + literal + '(?![\\p{L}\\p{M}\\p{N}_])',
      'giu'
    );
    for (const [path, text] of entries) {
      const counts = new Map();
      for (const [match] of text.matchAll(pattern)) {
        if (match !== preferred) counts.set(match, (counts.get(match) || 0) + 1);
      }
      for (const [found, count] of counts) {
        if (suggestions.length === 100) return { body: { suggestions, truncated: true } };
        suggestions.push({ path, found, preferred, count });
      }
    }
  }
  return { body: { suggestions, truncated: false } };
}

/** @type {import('@mdhaps/plugin-api').PluginDefinition<{rules?: string}>} */
module.exports = {
  routes: [{ method: 'POST', path: '/check', auth: 'editor', handler: check }],
};
