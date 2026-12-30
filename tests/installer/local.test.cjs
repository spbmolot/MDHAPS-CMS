/* eslint-disable @typescript-eslint/no-var-requires */
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { test } = require('node:test');
const { parseEnv } = require('node:util');

const source = path.resolve(__dirname, '../..');

function fixture(t) {
  const tmp = fs.mkdtempDisposableSync(path.join(os.tmpdir(), 'MDHAPS installer '));
  t.after(() => tmp.remove());
  const root = tmp.path;
  const files = [
    'install.js',
    'start.js',
    'deploy/installers/local.py',
    'docker-compose.yml',
    'package.json',
    'pnpm-lock.yaml',
    'pnpm-workspace.yaml',
    'packages/sdk/package.json',
    'core/api/requirements.txt',
    'core/api/app/db/init_db.py',
    'core/admin/package.json',
    'themes/default/package.json',
  ];
  for (const relative of files) {
    const output = path.join(root, relative);
    fs.mkdirSync(path.dirname(output), { recursive: true });
    fs.copyFileSync(path.join(source, relative), output);
  }
  const env = Object.fromEntries(
    Object.entries(process.env).filter(([k]) => !k.toUpperCase().startsWith('MDHAPS_'))
  );
  if (process.env.MDHAPS_PYTHON) env.MDHAPS_PYTHON = process.env.MDHAPS_PYTHON;
  env.MDHAPS_REDIS_URL = 'redis://127.0.0.1:6399/12';
  const run = (script, args, overrides = {}) => {
    const result = spawnSync(process.execPath, [path.join(root, script), ...args], {
      cwd: os.tmpdir(),
      encoding: 'utf8',
      env: { ...env, ...overrides },
      timeout: 30000,
      windowsHide: true,
    });
    assert.ifError(result.error);
    return result;
  };
  return { root, env, run, install: (args, overrides) => run('install.js', args, overrides) };
}

test('checkout without Git passes preflight without writing files, installing packages or starting Redis', (t) => {
  const { root, install } = fixture(t);
  const files = () => fs.readdirSync(root, { recursive: true }).sort();
  const before = files();
  const result = install(['--check']);
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /prerequisites OK/);
  assert.deepEqual(files(), before);
  fs.unlinkSync(path.join(root, 'pnpm-lock.yaml'));
  assert.match(install(['--check']).stderr, /missing pnpm-lock.yaml/);
});

test('unattended install stops before writes if a credential is missing or invalid', (t) => {
  const { root, install } = fixture(t);
  const result = install(['--yes'], { MDHAPS_ADMIN_EMAIL: 'fixture@example.com' });
  assert.equal(result.status, 1);
  assert.match(result.stderr, /MDHAPS_ADMIN_PASSWORD/);
  assert.equal(fs.existsSync(path.join(root, '.venv')), false);
  assert.equal(fs.existsSync(path.join(root, 'core/api/.env')), false);
});

test('unmanaged database and existing configuration are preserved', (t) => {
  const { root, install } = fixture(t);
  const database = path.join(root, 'data/mdhaps.db');
  fs.mkdirSync(path.dirname(database));
  fs.writeFileSync(database, 'fixture');
  assert.match(install(['--yes']).stderr, /Existing SQLite/);
  const dotenv = path.join(root, 'core/api/.env');
  fs.writeFileSync(dotenv, 'ENVIRONMENT=production\n');
  assert.match(install(['--yes']).stderr, /unmanaged/);
  assert.equal(fs.readFileSync(dotenv, 'utf8'), 'ENVIRONMENT=production\n');
  assert.equal(fs.readFileSync(database, 'utf8'), 'fixture');
});

test('unsafe URLs and internal installation steps are rejected without logging credentials', (t) => {
  const { install } = fixture(t);
  for (const [key, value] of [
    ['MDHAPS_DATABASE_URL', 'mysql://root:fixture-secret@localhost/db'],
    ['MDHAPS_DATABASE_URL', 'postgresql+asyncpg://localhost:0000/fixture-secret'],
    ['MDHAPS_REDIS_URL', 'redis://localhost/0\nSECRET_KEY=fixture-secret'],
  ]) {
    const result = install(['--yes'], { [key]: value });
    assert.equal(result.status, 1);
    assert.match(result.stderr, new RegExp(key));
    assert.doesNotMatch(result.stdout + result.stderr, /fixture-secret/);
  }
  assert.equal(install(['--initialize-server']).status, 1);
});

test('secret generation is stable and the existing database cannot be silently redirected', (t) => {
  const { root, env, install } = fixture(t);
  const python = env.MDHAPS_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
  const code = [
    'import runpy',
    "m = runpy.run_path('deploy/installers/local.py')",
    "m['configure'](*m['settings']())",
  ].join('\n');
  const generate = () => {
    const result = spawnSync(python, ['-I', '-B', '-c', code], {
      cwd: root,
      encoding: 'utf8',
      env,
      windowsHide: true,
    });
    assert.ifError(result.error);
    assert.equal(result.status, 0, result.stderr);
    return fs.readFileSync(path.join(root, 'core/api/.env'), 'utf8');
  };
  const first = generate();
  assert.equal(first, generate());
  const config = parseEnv(first);
  assert.equal(config.DATABASE_URL, 'sqlite+aiosqlite:///../../data/mdhaps.db');
  assert.equal(config.REDIS_URL, env.MDHAPS_REDIS_URL);
  assert.equal(config.SEARCH_ENABLED, 'false');
  assert.equal(
    new Set([config.SECRET_KEY, config.JWT_SECRET_KEY, config.REVALIDATE_SECRET]).size,
    3
  );
  assert.match(config.JWT_SECRET_KEY, /^[a-f0-9]{64}$/);
  assert.match(
    install(['--yes'], { MDHAPS_DATABASE_URL: 'postgresql+asyncpg://localhost/other' }).stderr,
    /Refusing/
  );
  assert.equal(first, generate());
});

test('Studio preflight checks all demo assets and preserves the original choice', (t) => {
  const { root, install } = fixture(t);
  const check = (theme = 'studio', env = {}) => install(['--check', '--theme', theme], env);
  assert.match(check('missing').stderr, /--theme/);
  assert.match(check('studio', { MDHAPS_THEME: 'default' }).stderr, /conflicts/);
  assert.match(check().stderr, /missing themes\/studio\/package.json/);
  const studio = [
    'themes/studio/package.json',
    'themes/studio/theme.json',
    'deploy/installers/studio.py',
    'examples/studio/site.json',
    'examples/studio/content.json',
    'examples/studio/translations.py',
    'examples/studio/translations.json',
  ];
  for (const relative of studio) {
    const output = path.join(root, relative);
    fs.mkdirSync(path.dirname(output), { recursive: true });
    fs.copyFileSync(path.join(source, relative), output);
  }
  const verified = check();
  assert.equal(verified.status, 0, verified.stderr);
  assert.equal(fs.existsSync(path.join(root, 'data')), false);
  const dotenv = path.join(root, 'core/api/.env');
  const saved = [
    '# Generated by MDHAPS local installer',
    'ENVIRONMENT=development',
    'MDHAPS_THEME=studio',
    'SECRET_KEY=fixture',
    'JWT_SECRET_KEY=fixture',
    'REDIS_URL=redis://127.0.0.1:6399/12',
    'DATABASE_URL=sqlite+aiosqlite:///../../data/mdhaps.db',
  ].join('\n');
  fs.writeFileSync(dotenv, saved);
  assert.match(check('default').stderr, /Refusing to change MDHAPS_THEME/);
  fs.unlinkSync(path.join(root, studio.at(-1)));
  assert.match(install(['--check']).stderr, /missing examples\/studio\/translations.json/);
  assert.equal(fs.readFileSync(dotenv, 'utf8'), saved);
});

test('changing the theme or port replaces inherited cache and runtime endpoints', () => {
  const { themeEndpoints } = require('../../start.js');
  let env = themeEndpoints('default', 3010);
  assert.equal(env.THEME_REVALIDATE_URL, 'http://127.0.0.1:3010/api/revalidate');
  env = { ...env, ...themeEndpoints('studio', 3012) };
  assert.deepEqual(env, {
    THEME_REVALIDATE_URL: '',
    THEME_RUNTIME_URL: 'http://127.0.0.1:3012/api/theme-runtime',
  });
  env = { ...env, ...themeEndpoints('default', 3545) };
  assert.deepEqual(env, {
    THEME_REVALIDATE_URL: 'http://127.0.0.1:3545/api/revalidate',
    THEME_RUNTIME_URL: 'http://127.0.0.1:3545/api/theme-runtime',
  });
});

test('launcher refuses incomplete installs, production, path traversal and conflicting ports', (t) => {
  const { root, run } = fixture(t);
  const check = (options) => run('start.js', ['--check'], options).stderr;
  assert.match(check(), /Missing local/);
  for (const relative of [
    process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python',
    'packages/sdk/dist/index.js',
    'core/admin/node_modules/next/dist/bin/next',
    'themes/default/node_modules/next/dist/bin/next',
  ]) {
    const file = path.join(root, relative);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, '');
  }
  const dotenv = path.join(root, 'core/api/.env');
  fs.writeFileSync(dotenv, 'ENVIRONMENT=production\n');
  assert.match(check(), /development only/);
  fs.writeFileSync(dotenv, 'ENVIRONMENT=development\n');
  assert.match(check({ ADMIN_PORT: '3010', THEME_PORT: '3010' }), /distinct ports/);
  assert.match(check({ API_PORT: '65536' }), /distinct ports/);
  fs.mkdirSync(path.join(root, 'config'));
  fs.writeFileSync(path.join(root, 'config/theme-settings.json'), '{"active":"../../elsewhere"}');
  assert.match(check(), /Invalid active theme/);
});
