'use strict';

function failure(code, message) {
  return { body: { error: { code, message } } };
}

function count(req) {
  const { fields, unit, skip_short: skipShort } = req.body || {};
  if (!fields || typeof fields !== 'object' || Array.isArray(fields)) {
    return failure('bad_request', 'Expected text fields.');
  }
  const entries = Object.entries(fields);
  if (
    entries.length > 500 ||
    entries.some(([path, text]) => typeof text !== 'string' || !path || path.length > 512) ||
    entries.reduce((size, [, text]) => size + text.length, 0) > 100000
  ) {
    return failure('bad_request', 'Count up to 100000 characters in up to 500 fields.');
  }
  if (unit !== 'words' && unit !== 'characters') {
    return failure('bad_request', 'Count words or characters.');
  }
  const rows = [];
  for (const [path, text] of entries) {
    const words = text.match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || [];
    if (skipShort === true && words.length < 3) continue;
    rows.push({ path, count: unit === 'words' ? words.length : Array.from(text.trim()).length });
  }
  return { body: { rows } };
}

/** @type {import('@mdhaps/plugin-api').PluginDefinition} */
module.exports = {
  routes: [{ method: 'POST', path: '/count', auth: 'editor', handler: count }],
};
