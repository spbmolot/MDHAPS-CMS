import { existsSync, lstatSync, readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

import {
  AFTER_HOOKS,
  BEFORE_HOOKS,
  FIELD_TYPES,
  type PluginManifest,
  type RouteAuth,
  type RouteDefinition,
} from '@mdhaps/plugin-api';

import { ApprovalError, approvals, checkTree, SLUG } from './approvals';
import { loadPythonPlugin } from './python';

export const KNOWN_HOOKS: readonly string[] = [...BEFORE_HOOKS, ...AFTER_HOOKS];
const METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'];
const AUTH_LEVELS: RouteAuth[] = ['public', 'user', 'editor', 'admin'];
const TYPE_NAME = /^[a-z][a-z0-9_]*$/;
const KNOWN_FIELDS = new Set<string>(FIELD_TYPES);
const MAX_COMPOSITE_DEPTH = 4;

type Handler = (...args: unknown[]) => unknown;

export interface LoadedRoute {
  method: string;
  path: string;
  auth: RouteAuth;
  segments: string[];
  handler: Handler;
}

export interface LoadedPlugin {
  slug: string;
  dir: string;
  manifest: PluginManifest;
  hooks: Record<string, Handler>;
  routes: LoadedRoute[];
  /** Why the plugin cannot run; it is still listed so the admin can show it */
  error?: string;
}

class ManifestError extends Error {}

function fail(message: string): never {
  throw new ManifestError(message);
}

/** Validate plugin-owned types and extensions before advertising them to the API. */
function checkFields(where: string, fields: unknown, depth = 0, insideBlock = false): void {
  if (!Array.isArray(fields) || (depth && fields.length === 0)) {
    fail(`${where}: expected a ${depth ? 'non-empty ' : ''}list of fields`);
  }
  const names = new Set<string>();
  for (const field of fields as Record<string, unknown>[]) {
    if (
      typeof field?.name !== 'string' ||
      !field.name ||
      field.name.length > 100 ||
      typeof field.type !== 'string' ||
      !KNOWN_FIELDS.has(field.type) ||
      typeof field.label !== 'string' ||
      !field.label ||
      field.label.length > 200
    ) {
      fail(`${where}: every field needs a name, supported type and label`);
    }
    const { name, type } = field;
    const path = `${where}.${name}`;
    if (names.has(name)) fail(`${path}: duplicate field name`);
    names.add(name);
    if (insideBlock && name === 'type') fail(`${path}: type is reserved for the block name`);
    const composite = type === 'object' || type === 'array' || type === 'blocks';
    if ((depth || composite) && (!name.trim() || name.includes('.'))) {
      fail(`${path}: invalid field path segment`);
    }
    if (depth && field.source) fail(`${path}: nested fields cannot specify a source`);
    if (composite && depth >= MAX_COMPOSITE_DEPTH) {
      fail(`${path}: at most ${MAX_COMPOSITE_DEPTH} composite levels are allowed`);
    }
    const limit = field.maxItems ?? field.max_items;
    if (
      limit != null &&
      ((type !== 'array' && type !== 'blocks') ||
        typeof limit !== 'number' ||
        !Number.isSafeInteger(limit) ||
        limit < 1)
    ) {
      fail(`${path}: maxItems must be a positive integer on an array or blocks field`);
    }
    if (type !== 'object' && field.children != null) fail(`${path}: unexpected children`);
    if (type !== 'array' && field.item != null) fail(`${path}: unexpected item`);
    if (type !== 'blocks' && field.block_types != null) fail(`${path}: unexpected block_types`);

    if (type === 'object') {
      checkFields(`${path}.children`, field.children, depth + 1);
    } else if (type === 'array') {
      const item = field.item as Record<string, unknown> | undefined;
      if (!item || typeof item !== 'object' || Array.isArray(item)) {
        fail(`${path}.item: expected a scalar or object definition`);
      }
      if (item.type === undefined || item.type === 'object') {
        checkFields(`${path}.item.children`, item.children, depth + 1);
      } else {
        if (
          item.type === 'array' ||
          item.type === 'blocks' ||
          (item.type !== 'select' && item.options != null) ||
          (item.type !== 'relation' && item.relation_type != null)
        ) {
          fail(`${path}.item: invalid scalar definition`);
        }
        checkFields(`${path}.item`, [{ ...item, name: 'value', label: 'Value' }], depth + 1);
      }
    } else if (type === 'blocks') {
      if (!Array.isArray(field.block_types) || !field.block_types.length) {
        fail(`${path}.block_types: expected a non-empty list of blocks`);
      }
      const variants = new Set<string>();
      for (const block of field.block_types as Record<string, unknown>[]) {
        if (
          typeof block?.name !== 'string' ||
          !TYPE_NAME.test(block.name) ||
          block.name.length > 100 ||
          typeof block.label !== 'string' ||
          !block.label ||
          block.label.length > 200
        ) {
          fail(`${path}.block_types: every block needs a machine name and label`);
        }
        if (variants.has(block.name)) fail(`${path}: duplicate block name "${block.name}"`);
        variants.add(block.name);
        checkFields(`${path}.block_types.${block.name}.children`, block.children, depth + 1, true);
      }
    } else if (type === 'select') {
      const options = field.options;
      if (
        !Array.isArray(options) ||
        !options.length ||
        options.some((v) => typeof v !== 'string' || !v) ||
        new Set(options).size !== options.length
      ) {
        fail(`${path}.options: expected unique non-empty strings`);
      }
    }
  }
}

export function readManifest(dir: string): PluginManifest {
  const file = path.join(dir, 'plugin.json');
  let data: unknown;
  try {
    data = JSON.parse(readFileSync(file, 'utf8'));
  } catch (e) {
    fail(`plugin.json: ${(e as Error).message}`);
  }
  return parseManifest(data, path.basename(dir));
}

export function parseManifest(data: unknown, folderName: string): PluginManifest {
  if (!data || typeof data !== 'object' || Array.isArray(data))
    fail('plugin.json must be an object');
  const m = data as Record<string, unknown>;

  if (typeof m.slug !== 'string' || !SLUG.test(m.slug))
    fail('slug: lower case letters, digits and "-"');
  if (m.slug !== folderName) fail(`slug "${m.slug}" must match the folder name "${folderName}"`);
  if (m.runtime !== undefined && m.runtime !== 'node' && m.runtime !== 'python') {
    fail('runtime must be node or python');
  }
  for (const key of ['name', 'version'] as const) {
    if (typeof m[key] !== 'string' || !(m[key] as string).trim()) fail(`${key} is required`);
  }
  for (const key of ['description', 'author', 'homepage', 'main'] as const) {
    if (m[key] !== undefined && typeof m[key] !== 'string') fail(`${key} must be a string`);
  }

  if (m.settings !== undefined) {
    const s = m.settings as Record<string, unknown>;
    if (!s || s.type !== 'object' || typeof s.properties !== 'object' || s.properties === null) {
      fail('settings must be {"type": "object", "properties": {...}}');
    }
    for (const [key, prop] of Object.entries(s.properties as Record<string, { type?: string }>)) {
      if (!['string', 'number', 'integer', 'boolean'].includes(prop?.type ?? '')) {
        fail(`settings.${key}: type must be string, number, integer or boolean`);
      }
    }
  }

  if (m.contentTypes !== undefined) {
    if (!Array.isArray(m.contentTypes)) fail('contentTypes must be a list');
    for (const t of m.contentTypes as Record<string, unknown>[]) {
      if (typeof t?.name !== 'string' || !TYPE_NAME.test(t.name))
        fail('contentTypes: name must be like "product"');
      if (typeof t.label !== 'string') fail(`contentTypes.${t.name}: label is required`);
      checkFields(`contentTypes.${t.name}`, t.fields);
    }
  }
  if (m.fields !== undefined) {
    if (!m.fields || typeof m.fields !== 'object' || Array.isArray(m.fields))
      fail('fields must be {"type": [...]}');
    for (const [type, fields] of Object.entries(m.fields as Record<string, unknown>)) {
      checkFields(`fields.${type}`, fields);
    }
  }
  if (m.adminActions !== undefined) {
    const PLACEMENTS = ['translation-editor', 'content-editor', 'media-library'];
    const ACTION_ID = /^[a-z0-9][a-z0-9-]*$/;
    const ACTION_LOCALE = /^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$/;
    if (!Array.isArray(m.adminActions)) fail('adminActions must be a list');
    for (const [index, action] of (m.adminActions as Record<string, unknown>[]).entries()) {
      const where = `adminActions[${index}]`;
      if (!action || typeof action !== 'object') fail(`${where}: must be an object`);
      for (const key of ['id', 'label', 'placement', 'route', 'auth'] as const) {
        if (typeof action?.[key] !== 'string' || !(action[key] as string))
          fail(`${where}: ${key} is required`);
      }
      if (!ACTION_ID.test(action.id as string))
        fail(`${where}: id must be slug-like ("translate")`);
      if (!PLACEMENTS.includes(action.placement as string)) {
        fail(`${where}: placement must be one of ${PLACEMENTS.join(', ')}`);
      }
      if (!AUTH_LEVELS.includes(action.auth as RouteAuth))
        fail(`${where}: auth must be one of ${AUTH_LEVELS.join(', ')}`);
      if (!(action.route as string).startsWith('/')) fail(`${where}: route must start with "/"`);
      if (action.labels !== undefined) {
        const labels = action.labels as Record<string, unknown>;
        if (!labels || typeof labels !== 'object' || Array.isArray(labels))
          fail(`${where}: labels must be {"language": "caption"}`);
        for (const [locale, caption] of Object.entries(labels)) {
          if (!ACTION_LOCALE.test(locale) || typeof caption !== 'string' || !caption)
            fail(`${where}: labels.${locale} must be a caption for a language like "ru"`);
        }
      }
    }
  }
  return m as unknown as PluginManifest;
}

function compileRoute(route: RouteDefinition, index: number): LoadedRoute {
  const where = `routes[${index}]`;
  const method = String(route?.method ?? '').toUpperCase();
  if (!METHODS.includes(method)) fail(`${where}: method must be one of ${METHODS.join(', ')}`);
  if (typeof route.path !== 'string' || !route.path.startsWith('/'))
    fail(`${where}: path must start with "/"`);
  if (!AUTH_LEVELS.includes(route.auth))
    fail(`${where}: auth must be one of ${AUTH_LEVELS.join(', ')}`);
  if (typeof route.handler !== 'function') fail(`${where}: handler must be a function`);
  return {
    method,
    path: route.path,
    auth: route.auth,
    segments: route.path.split('/').filter(Boolean),
    handler: route.handler as Handler,
  };
}

/** "/items/:id" matched against "/items/42" gives {id: "42"} */
export function matchRoute(
  route: LoadedRoute,
  method: string,
  urlPath: string
): Record<string, string> | null {
  if (route.method !== method.toUpperCase()) return null;
  const parts = urlPath.split('/').filter(Boolean);
  if (parts.length !== route.segments.length) return null;
  const params: Record<string, string> = {};
  for (let i = 0; i < parts.length; i++) {
    const segment = route.segments[i];
    if (segment.startsWith(':')) params[segment.slice(1)] = decodeURIComponent(parts[i]);
    else if (segment !== parts[i]) return null;
  }
  return params;
}

function entryName(manifest: PluginManifest) {
  return manifest.main ?? (manifest.runtime === 'python' ? 'index.py' : 'index.js');
}

function preflight(dir: string, version: string) {
  try {
    checkTree(dir);
    const manifest = readManifest(dir);
    if (manifest.version !== version) throw new ApprovalError('Version mismatch');
    const main = entryName(manifest);
    if (
      path.isAbsolute(main) ||
      main.includes(':') ||
      main.split(/[\\/]/).includes('..') ||
      !lstatSync(path.resolve(dir, main)).isFile()
    )
      throw new ApprovalError('Invalid entry point');
    return manifest;
  } catch (error) {
    // Do not include JSON parser excerpts, filesystem errors or untrusted manifest data.
    const reason = error instanceof ApprovalError ? error.message : 'Invalid manifest or files';
    throw new ApprovalError(`${reason} for ${path.basename(dir)} in approved.json`);
  }
}

async function loadPlugin(dir: string, approved?: PluginManifest): Promise<LoadedPlugin> {
  const slug = path.basename(dir);
  let manifest: PluginManifest = { slug, name: slug, version: '?' };
  try {
    manifest = approved ?? readManifest(dir);
    const python = manifest.runtime === 'python';
    const main = entryName(manifest);
    const entry = path.resolve(dir, main);
    if (!entry.startsWith(path.resolve(dir) + path.sep))
      fail('main must be inside the plugin folder');
    if (!existsSync(entry)) fail(`entry module not found: ${main}`);

    // Python reopens its script for every call. Check for replaced files again.
    const recheck =
      approved &&
      (() => {
        const current = preflight(dir, approved.version);
        if (current.runtime !== approved.runtime || entryName(current) !== main)
          throw new ApprovalError('Plugin entry point changed. Restart the service.');
      });
    const mod = python
      ? await loadPythonPlugin(entry, recheck)
      : await import(pathToFileURL(entry).href);
    const definition = (mod.default ?? mod) as {
      hooks?: Record<string, unknown>;
      routes?: unknown;
    };
    if (!definition || typeof definition !== 'object')
      fail('the module must export definePlugin({...})');

    const hooks: Record<string, Handler> = {};
    for (const [name, fn] of Object.entries(definition.hooks ?? {})) {
      if (!KNOWN_HOOKS.includes(name))
        fail(`unknown hook "${name}" (known: ${KNOWN_HOOKS.join(', ')})`);
      if (typeof fn !== 'function') fail(`hook "${name}" must be a function`);
      hooks[name] = fn as Handler;
    }
    if (definition.routes !== undefined && !Array.isArray(definition.routes))
      fail('routes must be a list');
    const routes = ((definition.routes as RouteDefinition[] | undefined) ?? []).map(compileRoute);

    // Admin buttons POST to their route — a dead link means a dead button, so fail the load
    for (const [index, action] of (manifest.adminActions ?? []).entries()) {
      const target = routes.find((r) => r.method === 'POST' && r.path === action.route);
      if (!target) {
        fail(
          `adminActions[${index}]: route "${action.route}" is not declared as a POST route in ${main}`
        );
      }
    }

    return { slug, dir, manifest, hooks, routes };
  } catch (e) {
    const message = approved
      ? 'Approved plugin failed to load'
      : e instanceof ManifestError
        ? e.message
        : `failed to load: ${(e as Error).message}`;
    return { slug, dir, manifest, hooks: {}, routes: [], error: message };
  }
}

/** Production verifies the entire list before importing any Node or Python module. */
export async function loadPlugins(
  pluginsDir: string,
  warn: (message: string) => void = console.warn
): Promise<LoadedPlugin[]> {
  if (process.env.NODE_ENV === 'production') {
    const checked = approvals(pluginsDir, warn).map(({ slug, version }) => {
      const dir = path.join(pluginsDir, slug);
      return { dir, manifest: preflight(dir, version) };
    });
    return Promise.all(checked.map(({ dir, manifest }) => loadPlugin(dir, manifest)));
  }
  if (!existsSync(pluginsDir)) return [];
  const dirs = readdirSync(pluginsDir)
    .map((name) => path.join(pluginsDir, name))
    .filter((dir) => statSync(dir).isDirectory() && existsSync(path.join(dir, 'plugin.json')))
    .sort();
  return Promise.all(dirs.map((dir) => loadPlugin(dir)));
}
