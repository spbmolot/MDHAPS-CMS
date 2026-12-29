// Run from your generated project. Never export MDHAPS_TOKEN to the browser.
import { createHash, randomUUID } from 'node:crypto';
import { readFile, rename, writeFile } from 'node:fs/promises';

const file = (name) => new URL('../' + name, import.meta.url);
const readJSON = async (name) => JSON.parse(await readFile(file(name), 'utf8'));
const receipt = '.mdhaps-starter.json';
const languages = {
  en: ['English', 'English'],
  ru: ['Russian', 'Русский'],
  de: ['German', 'Deutsch'],
  es: ['Spanish', 'Español'],
  fr: ['French', 'Français'],
  pt: ['Portuguese', 'Português'],
  zh: ['Chinese', '中文'],
  ja: ['Japanese', '日本語'],
  hi: ['Hindi', 'हिन्दी'],
  ar: ['Arabic', 'العربية'],
};

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function endpoint() {
  let url;
  try {
    url = new URL(process.env.MDHAPS_API_URL);
  } catch {
    throw new Error('Set MDHAPS_API_URL to the CMS API, including /api.');
  }
  const local = ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname);
  assert(
    (url.protocol === 'https:' || (local && url.protocol === 'http:')) &&
      !url.username && !url.password && !url.hash && !url.search && /\/api\/?$/.test(url.pathname),
    'Use an HTTPS API URL ending in /api, without credentials or parameters. HTTP is allowed on loopback.'
  );
  assert(process.env.MDHAPS_TOKEN?.trim(), 'Set MDHAPS_TOKEN to your operator access token.');
  return url.origin + url.pathname.replace(/\/$/, '');
}

function client(api) {
  return async (path, body, optional = false) => {
    const method = body === undefined ? 'GET' : 'POST';
    const response = await fetch(api + path, {
      method,
      headers: {
        Authorization: 'Bearer ' + process.env.MDHAPS_TOKEN,
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body: JSON.stringify(body),
      redirect: 'error',
      signal: AbortSignal.timeout(30000),
    });
    if (response.status === 204) return;
    const result = await response.json().catch(() => null);
    if (optional && response.status === 404) return null;
    if (!response.ok || result === null) {
      const code = result?.detail?.code;
      const reason = /^[a-z_]{1,60}$/.test(code ?? '') ? ' (' + code + ')' : '';
      const error = new Error(method + ' ' + path + ' returned HTTP ' + response.status + reason);
      error.code = code;
      error.status = response.status;
      throw error;
    }
    return result;
  };
}

async function loadReceipt(api, starter, removing) {
  let state;
  try {
    state = await readJSON(receipt);
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    assert(!removing, 'No local receipt. Nothing will be deleted.');
    return { api, starter, models: {}, records: {} };
  }
  assert(state.api === api && state.starter === starter, 'The receipt belongs to a different API or starter.');
  return state;
}

async function save(state) {
  const temp = file(receipt + '.' + randomUUID());
  await writeFile(temp, JSON.stringify(state, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
  await rename(temp, file(receipt));
}

function entries(data) {
  const schema = { agency: 'service', journal: 'article', catalog: 'product' };
  const { starter, type, homeType, locales } = data;
  assert(Object.hasOwn(schema, starter) && schema[starter] === type && homeType === 'landing', 'Unexpected starter schema.');
  assert(locales.length === new Set(locales).size && locales.every((code) => Object.hasOwn(languages, code)), 'Invalid locales.');
  assert(data.models.length === 2 && data.models[0].name === homeType && data.models[1].name === type, 'Unexpected content models.');
  const result = new Map();
  for (const [kind, rows] of [[homeType, data.pages], [type, data.items]]) {
    for (const row of rows) {
      const key = kind + '/' + row.slug;
      assert(/^[a-z0-9-]+$/.test(row.slug) && !result.has(key), 'Invalid or duplicate slug.');
      assert(locales.every((code) => row[code]?.title), 'Missing localized title for ' + key);
      result.set(key, { kind, row });
    }
  }
  return result;
}

async function preflight(request, data, state, records) {
  const me = await request('/auth/me');
  for (const grant of ['content_types:manage', 'content:publish', 'translations:publish', 'locales:manage', 'forms:manage']) {
    assert(me.permissions.includes(grant), 'Missing permission ' + grant);
  }
  assert((await request('/editorial/policy')).enabled === false, 'Install demo content on a fresh CMS without mandatory review.');
  const locales = await request('/i18n/locales?active_only=false');
  const primary = locales.find((item) => item.is_default)?.code ?? 'en';
  assert(data.locales.includes(primary), 'The default locale must be supported by the project.');
  assert(!state.primary || state.primary === primary, 'The CMS default locale has changed.');
  state.primary = primary;
  for (const item of locales) {
    assert(!data.locales.includes(item.code) || item.is_active, 'Inactive locale ' + item.code);
  }
  const models = await request('/content-types');
  for (const model of data.models) {
    const current = models.find((item) => item.name === model.name);
    const saved = state.models[model.name];
    assert(current?.id === saved?.id && current?.updated_at === saved?.updated_at, 'Existing or changed model ' + model.name);
  }
  const forms = await request('/forms');
  const form = forms.forms.find((item) => item.slug === data.form.slug);
  assert(form?.id === state.form && (!form || form.version === 1), 'Existing or changed form ' + data.form.slug);
  for (const key of records.keys()) {
    const saved = state.records[key];
    const source = await request('/content/' + key, undefined, true);
    assert(
      source?.id === saved?.id && (!source || (source.version === 1 && source.meta?.mdhaps_starter === data.starter)),
      'Existing or changed record ' + key
    );
    if (source) {
      const { items } = await request('/i18n/content/' + key + '/translations');
      assert(
        items.length === Object.keys(saved.translations).length &&
          items.every((item) => saved.translations[item.locale_code] === item.id && item.version === 1),
        'Changed translations for ' + key
      );
    }
  }
  return data.locales.filter((code) => !locales.some((item) => item.code === code));
}

async function apply(request, data, state, records, missing) {
  await save(state);
  for (const code of missing) {
    const [name, native_name] = languages[code];
    await request('/i18n/locales', {
      code, name, native_name, direction: code === 'ar' ? 'rtl' : 'ltr', is_default: code === state.primary,
    });
  }
  for (const model of data.models) {
    if (state.models[model.name]) continue;
    const { id, updated_at } = await request('/content-types', model);
    state.models[model.name] = { id, updated_at };
    await save(state);
  }
  if (!state.form) {
    state.form = (await request('/forms', data.form)).id;
    await save(state);
  }
  for (const [key, { kind, row }] of records) {
    if (!state.records[key]) {
      const result = await request('/content/' + kind, {
        slug: row.slug,
        fields: row[state.primary],
        status: 'published',
        meta: { mdhaps_starter: data.starter },
      });
      state.records[key] = { id: result.id, translations: {} };
      await save(state);
    }
    const record = state.records[key];
    for (const code of data.locales) {
      if (code === state.primary || record.translations[code]) continue;
      const translation = await request('/i18n/content/' + key + '/translations', {
        locale_code: code,
        fields: row[code],
        status: 'published',
        expected_content_id: record.id,
        expected_source_version: 1,
      });
      record.translations[code] = translation.id;
      await save(state);
    }
  }
  console.log('Ready: ' + records.size + ' records, ' + data.locales.length + ' locales, form ' + data.form.slug);
}

async function remove(request, state) {
  let removed = 0;
  for (const [key, record] of Object.entries(state.records)) {
    assert(/^[a-z]+\/[a-z0-9-]+$/.test(key), 'Invalid record key in receipt.');
    const [kind, slug] = key.split('/');
    const impact = await request('/site-audit/impact/' + encodeURIComponent(record.id) + '?refresh=true&limit=1', undefined, true);
    if (impact && impact.direct_total !== 0) {
      console.log('Kept ' + key + ' (referenced or audit unavailable).');
      continue;
    }
    try {
      await request('/starters/remove-demo', {
        starter: state.starter,
        kind, slug, id: record.id,
        translations: Object.values(record.translations),
      });
      removed++;
    } catch (error) {
      if (error.status === 409 && error.code === 'demo_changed') {
        console.log('Kept ' + key + ' (changed or in use).');
        continue;
      }
      if (error.status !== 404 || error.code !== 'demo_missing') throw error;
    }
    delete state.records[key];
    await save(state);
  }
  console.log('Removed ' + removed + ' demo records. Models, languages, forms and leads are retained.');
}

async function main() {
  const action = process.argv[2] || 'check';
  assert(['check', 'apply', 'remove'].includes(action) && process.argv.length <= 3, 'Usage: node tools/starter.mjs check|apply|remove');
  const api = endpoint();
  const request = client(api);
  const data = await readJSON('starter.json');
  const state = await loadReceipt(api, data.starter, action === 'remove');
  const info = await request('/themes/check-compatibility', await readJSON('theme.json'));
  assert(info.compatible === true, 'Incompatible theme. No changes made.');
  if (action === 'remove') return remove(request, state);

  const records = entries(data);
  const fingerprint = createHash('sha256').update(JSON.stringify(data)).digest('hex');
  assert(!state.fingerprint || state.fingerprint === fingerprint, 'The applied starter data has changed. Use a fresh installation.');
  state.fingerprint = fingerprint;
  const missing = await preflight(request, data, state, records);
  if (action === 'check') {
    console.log('Compatible. No changes made. Starter: ' + data.starter + ', records: ' + records.size + ', missing locales: ' + missing.length);
    return;
  }
  await apply(request, data, state, records, missing);
}

main().catch((error) => {
  console.error('Starter: ' + error.message);
  process.exitCode = 1;
});
