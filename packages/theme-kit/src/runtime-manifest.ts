import type { ValidationError, ValidationResult } from './validator';

const capabilities = ['content', 'i18n', 'pageBlocks', 'forms', 'previewRoutes', 'menus'] as const;
export type ThemeCapability = (typeof capabilities)[number];

export interface ThemeRequirements {
  cms?: string;
  mdhaps?: string;
  api?: string;
  sdk?: string;
  capabilities?: readonly ThemeCapability[];
}

/** theme.json as read by the CMS. Design tokens and component slots live in ThemeManifest. */
export interface RuntimeThemeManifest {
  name: string;
  version: string;
  displayName?: string;
  description?: string;
  author?: string;
  license?: string;
  screenshot?: string;
  requires?: ThemeRequirements;
  mdhapsVersion?: string;
  locales?: readonly string[];
  reservedSlugs?: readonly string[];
  pageBlocks?: readonly string[];
  previewRoutes?: Readonly<Record<string, string>>;
  contentTypes?: readonly unknown[];
  pages?: Readonly<Record<string, string>>;
  settings?: Readonly<Record<string, unknown>>;
}

type JsonObject = Record<string, unknown>;
type ErrorReporter = (path: string, message: string) => void;

function object(value: unknown): value is JsonObject {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

// Keep the stable x.y.z comparator grammar aligned with extension_contract.py.
// Local validation only checks syntax. The target CMS checks actual versions.
const part = '(?:0|[1-9][0-9]{0,8})';
const term = new RegExp('^(?:>=|<=|>|<|=|\\^|~)?' + [part, part, part].join('\\.') + '$');

function range(value: unknown) {
  return (
    typeof value === 'string' &&
    value.length <= 256 &&
    !/[^\t-\r -~]/.test(value) &&
    value
      .trim()
      .split(/\s+/)
      .every((item) => term.test(item))
  );
}

function strings(value: unknown, accept: (value: string) => boolean): value is string[] {
  return (
    Array.isArray(value) &&
    value.every((item) => typeof item === 'string' && accept(item)) &&
    new Set(value).size === value.length
  );
}

function requirements(value: unknown, error: ErrorReporter) {
  if (!object(value)) return error('requires', 'Expected a requirements object');
  for (const [key, item] of Object.entries(value)) {
    const path = 'requires.' + key;
    if (key === 'capabilities') {
      if (!strings(item, (name) => capabilities.some((capability) => name === capability)))
        error(path, 'Expected unique supported theme capabilities');
    } else if (!['cms', 'mdhaps', 'api', 'sdk'].includes(key)) {
      error(path, 'Unknown theme requirement');
    } else if (!range(item)) {
      error(path, 'Expected a stable version or comparators such as >=1.8.0 <2.0.0');
    }
  }
}

// The API appends private preview tokens to these paths. Match themes.py exactly.
function previewRoutes(value: unknown, error: ErrorReporter) {
  if (!object(value)) return error('previewRoutes', 'Expected a map of content types to routes');
  const route = /^(?:\/\[locale\])?(?:\/[a-zA-Z0-9_-]+)*\/\[slug\](?:\?lang=\[locale\])?$/;
  for (const [kind, path] of Object.entries(value)) {
    if (
      !/^[a-z][a-z0-9_-]{0,99}$/.test(kind) ||
      typeof path !== 'string' ||
      path.length > 256 ||
      !route.test(path) ||
      path.indexOf('[locale]') !== path.lastIndexOf('[locale]') ||
      /^\/(?:admin|api|_next|uploads)\//i.test(path.replace(/^\/\[locale\]/, ''))
    )
      error(
        'previewRoutes.' + kind,
        'Expected a local preview path ending in [slug] with at most one [locale]'
      );
  }
}

/** Check a theme.json file, rejecting mixed design and runtime formats. */
export function validateRuntimeManifest(input: unknown): ValidationResult {
  const errors: ValidationError[] = [];
  const error: ErrorReporter = (path, message) => errors.push({ path, message, severity: 'error' });
  if (!object(input)) {
    error('$', 'Expected a theme.json object');
    return { valid: false, errors, warnings: [] };
  }
  if ('meta' in input || 'tokens' in input || 'slots' in input)
    error('$', 'Keep design tokens, slots and meta in a separate design manifest');
  if (typeof input.name !== 'string' || !input.name.trim())
    error('name', 'Expected a nonempty name');
  if (
    typeof input.version !== 'string' ||
    !/^(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}(?:-[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*)?(?:\+[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*)?$/.test(
      input.version
    )
  )
    error('version', 'Expected a semantic version');
  for (const key of ['description', 'author', 'license', 'displayName', 'screenshot']) {
    if (key in input && typeof input[key] !== 'string') error(key, 'Expected a string');
  }
  if ('requires' in input) requirements(input.requires, error);
  if ('mdhapsVersion' in input && !range(input.mdhapsVersion))
    error('mdhapsVersion', 'Expected a CMS version range');
  if ('previewRoutes' in input) previewRoutes(input.previewRoutes, error);
  if (
    'locales' in input &&
    (!strings(input.locales, (code) => /^[a-z]{2}(?:-[A-Z]{2})?$/.test(code)) ||
      !input.locales.length)
  )
    error('locales', 'Expected a nonempty list of unique locale codes');
  for (const key of ['pageBlocks', 'reservedSlugs']) {
    if (key in input && !strings(input[key], (name) => /^[a-zA-Z0-9_-]+$/.test(name)))
      error(key, 'Expected a list of unique identifiers');
  }
  if ('settings' in input && !object(input.settings))
    error('settings', 'Expected a settings object');
  if ('contentTypes' in input && !Array.isArray(input.contentTypes))
    error('contentTypes', 'Expected an array');
  if (
    'pages' in input &&
    (!object(input.pages) ||
      !Object.values(input.pages).every((route) => typeof route === 'string'))
  )
    error('pages', 'Expected a map of names to routes');
  return { valid: !errors.length, errors, warnings: [] };
}
