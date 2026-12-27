'use strict';

function failure(code, message) {
  return { body: { error: { code, message } } };
}

// Word boundaries of every script, including ones written without spaces
const segmenter = new Intl.Segmenter(undefined, { granularity: 'word' });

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
    let words = 0;
    for (const part of segmenter.segment(text)) if (part.isWordLike) words += 1;
    if (skipShort === true && words < 3) continue;
    rows.push({ path, count: unit === 'words' ? words : Array.from(text.trim()).length });
  }
  return { body: { rows } };
}

/** @type {import('@mdhaps/plugin-api').PluginDefinition} */
module.exports = {
  routes: [{ method: 'POST', path: '/count', auth: 'editor', handler: count }],
};
