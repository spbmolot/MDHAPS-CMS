import { existsSync, mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import path from 'node:path';

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import ranges from '../../../tests/compatibility/extension-ranges.json';
import { contractVersion, satisfies } from '../src/compatibility';
import { loadPlugins, parseManifest } from '../src/loader';
import { PluginRunner } from '../src/runner';
import { describe as describePlugin } from '../src/server';

const version = '1.0.0';
const allowed = { slug: 'allowed', version };
let root: string;
let plugins: string;
let file: string;

function plugin(slug: string, source = 'module.exports = {};', runtime = 'node') {
  const dir = path.join(plugins, slug);
  mkdirSync(dir);
  writeFileSync(
    path.join(dir, 'plugin.json'),
    JSON.stringify({ slug, version, runtime, name: slug })
  );
  writeFileSync(path.join(dir, runtime === 'node' ? 'index.js' : 'index.py'), source);
  return dir;
}

beforeEach(() => {
  // Vitest restricts dynamic imports to its workspace root.
  root = mkdtempSync(path.join(__dirname, '.host-test-'));
  plugins = path.join(root, 'plugins');
  mkdirSync(plugins);
  file = path.join(plugins, 'approved.json');
  vi.stubEnv('NODE_ENV', 'production');
});

afterEach(() => {
  vi.unstubAllEnvs();
  rmSync(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
});

describe('extension compatibility', () => {
  it('shares version range semantics with the API', () => {
    for (const [actual, requirement, expected, component] of ranges) {
      const value = contractVersion(String(component), String(actual));
      expect(satisfies(value, requirement)).toBe(expected);
    }
  });

  it.each([
    { requires: { cms: '<2.0.0' } },
    { requires: { cms: '>=2.1.0' } },
    { requires: { mdhaps: '^1.8.0' } },
    { requires: { api: '<1.0.0' } },
    { requires: { pluginApi: '^2.0.0' } },
    { requires: { capabilities: ['hooks', 'unsupported'] } },
    { requires: { capabilities: 'hooks' } },
    { requires: { sdk: '^1.0.0' } },
    { requires: { constructor: '1.8.0' } as Record<string, unknown> },
    { mdhapsVersion: '<2.0.0' },
    { mdhapsVersion: '>=2.1.0' },
    { requires: null },
  ])('rejects incompatible or unknown declarations (%#)', (extra) => {
    expect(() => parseManifest({ ...allowed, name: 'test', ...extra }, 'allowed')).toThrow();
  });

  it('checks the API contract independently from the build identifier', () => {
    const candidate = {
      ...allowed,
      name: 'Test',
      mdhapsVersion: '>=2.0.0',
      requires: { cms: '^2.0.0', api: '2.0.0' },
    };
    vi.stubEnv('API_VERSION', '2.0.0-beta.1');
    expect(() => parseManifest(candidate, 'allowed')).not.toThrow();
    vi.stubEnv('API_VERSION', '1.9.0');
    expect(() => parseManifest(candidate, 'allowed')).toThrow();
  });

  it('forwards requirements to the API when reporting installed plugins', async () => {
    const dir = plugin('allowed');
    const requires = { cms: '^2.0.0', pluginApi: '^1.2.0', capabilities: ['hooks'] };
    writeFileSync(
      path.join(dir, 'plugin.json'),
      JSON.stringify({ ...allowed, name: 'test', requires })
    );
    writeFileSync(file, JSON.stringify([allowed]));
    const [loaded] = await loadPlugins(plugins);
    expect(loaded.error).toBeUndefined();
    expect(describePlugin(loaded).requires).toEqual(requires);
  });

  it('blocks all imports in production and reports incompatible plugins in development', async () => {
    const marker = path.join(root, 'unexpected');
    const source = 'require("node:fs").writeFileSync(' + JSON.stringify(marker) + ', "loaded")';
    plugin('allowed', source);
    const dir = plugin('other', source);
    const other = { slug: 'other', version };
    writeFileSync(
      path.join(dir, 'plugin.json'),
      JSON.stringify({ ...other, name: 'test', requires: { pluginApi: '>=9.0.0' } })
    );
    writeFileSync(file, JSON.stringify([allowed, other]));
    await expect(loadPlugins(plugins)).rejects.toThrow('Incompatible requires.pluginApi');
    expect(existsSync(marker)).toBe(false);

    vi.stubEnv('NODE_ENV', 'development');
    rmSync(path.join(plugins, 'allowed'), { recursive: true });
    const [blocked] = await loadPlugins(plugins);
    expect(describePlugin(blocked).errorCode).toBe('extension_incompatible');
    expect(existsSync(marker)).toBe(false);
  });
});

describe('production approval', () => {
  it('warns about old installations and skips both runtimes until explicitly approved', async () => {
    const warn = vi.fn();
    const marker = path.join(root, 'unexpected');
    plugin('blocked', `require("node:fs").writeFileSync(${JSON.stringify(marker)}, "loaded")`);
    plugin('blocked-python', `open(${JSON.stringify(marker)}, "w").close()`, 'python');
    plugin('allowed');
    expect(await loadPlugins(plugins, warn)).toEqual([]);
    expect(warn).toHaveBeenCalledWith(expect.stringContaining('approved.json'));
    writeFileSync(file, JSON.stringify([allowed]));
    const loaded = await loadPlugins(plugins);
    expect(loaded.map((p) => p.slug)).toEqual(['allowed']);
    expect(loaded[0].error).toBeUndefined();
    expect(existsSync(marker)).toBe(false);
  });

  it.each([
    'secret-invalid-json',
    '{}',
    '[null]',
    JSON.stringify([allowed, allowed]),
    JSON.stringify([{ ...allowed, version: '*' }]),
    JSON.stringify([{ ...allowed, slug: '../outside' }]),
    JSON.stringify([{ ...allowed, extra: true }]),
  ])('rejects malformed or ambiguous approvals before loading (%#)', async (text) => {
    writeFileSync(file, text);
    await expect(loadPlugins(plugins)).rejects.toThrow('approved.json');
    await expect(loadPlugins(plugins)).rejects.not.toThrow('secret-invalid-json');
  });

  it('preflights every version before importing the first module', async () => {
    const marker = path.join(root, 'unexpected');
    plugin('allowed', `require("node:fs").writeFileSync(${JSON.stringify(marker)}, "loaded")`);
    plugin('other');
    writeFileSync(file, JSON.stringify([allowed, { slug: 'other', version: '1.2.3' }]));
    await expect(loadPlugins(plugins)).rejects.toThrow('Version mismatch');
    expect(existsSync(marker)).toBe(false);
  });

  it('rejects linked plugin directories and linked descendants even when not the entry point', async () => {
    const dir = plugin('allowed');
    const outside = path.join(root, 'outside');
    mkdirSync(outside);
    symlinkSync(outside, path.join(dir, 'assets'), 'junction');
    writeFileSync(file, JSON.stringify([allowed]));
    await expect(loadPlugins(plugins)).rejects.toThrow('link');
    symlinkSync(dir, path.join(plugins, 'other'), 'junction');
    writeFileSync(file, JSON.stringify([{ slug: 'other', version }]));
    await expect(loadPlugins(plugins)).rejects.toThrow('linked approved plugin directory');
  });

  it('rejects a linked list or plugin root', async () => {
    const linked = path.join(root, 'linked');
    symlinkSync(plugins, linked, 'junction');
    await expect(loadPlugins(linked)).rejects.toThrow('PLUGINS_DIR');
    const listDirectory = path.join(root, 'list');
    mkdirSync(listDirectory);
    symlinkSync(listDirectory, file, 'junction');
    await expect(loadPlugins(plugins)).rejects.toThrow('approved.json');
  });

  it('checks Python files again before executing a hook', async () => {
    const dir = plugin(
      'allowed',
      'hooks = {"content.created": lambda payload, ctx: None}',
      'python'
    );
    writeFileSync(file, JSON.stringify([allowed]));
    const [loaded] = await loadPlugins(plugins);
    expect(loaded.error).toBeUndefined();
    writeFileSync(
      path.join(dir, 'plugin.json'),
      JSON.stringify({ ...allowed, name: 'A', version: '2.0.0', runtime: 'python' })
    );
    expect(() => loaded.hooks['content.created']()).toThrow('Version mismatch');
  });

  it('keeps messages, stack traces, settings and arbitrary metadata out of production logs', async () => {
    plugin(
      'allowed',
      `
      function fail(event, ctx) {
        ctx.log.error("private payload", { settings: ctx.settings, level: "info" });
        throw new Error("private exception");
      }
      module.exports = {
        hooks: { "content.beforeSave": fail, "content.created": fail },
        routes: [{ method: 'GET', path: '/check', auth: 'user', handler: fail }]
      };
    `
    );
    plugin('bad', 'throw new Error("private startup error")');
    writeFileSync(file, JSON.stringify([allowed, { slug: 'bad', version }]));
    const loaded = await loadPlugins(plugins);
    expect(loaded[1].error).toBe('Approved plugin failed to load');
    const log = vi.fn();
    const runner = new PluginRunner(loaded, { apiOrigin: '', timeoutMs: 1000, log });
    const call = { slug: 'allowed', settings: { apiKey: 'private key' } };
    const before = await runner.runBefore('content.beforeSave', [call], {}, {});
    const after = await runner.runAfter('content.created', [call], {}, {});
    const route = await runner.runRoute(
      call,
      { method: 'GET', path: '/check', headers: {}, body: null, query: {} },
      {}
    );
    expect(log).toHaveBeenCalledTimes(6);
    expect(JSON.stringify([before, after, route, log.mock.calls])).not.toContain('private');
  });
});
