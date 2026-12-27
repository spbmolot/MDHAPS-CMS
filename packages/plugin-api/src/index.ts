/**
 * MDHAPS plugin contract.
 *
 * A plugin is a folder in plugins/ with a plugin.json manifest and a Node.js
 * module. The module exports `definePlugin({...})`. The plugin host
 * (core/plugin-host) runs it in its own process; the plugin sees the CMS only
 * through the hook payloads and `ctx.api` (the MDHAPS HTTP API).
 */

// ---------------------------------------------------------------- manifest

export const FIELD_TYPES = [
  'text',
  'textarea',
  'richtext',
  'number',
  'boolean',
  'date',
  'datetime',
  'image',
  'file',
  'select',
  'relation',
  'object',
  'array',
  'blocks',
] as const;

/** Field of a content type, the same shape the admin forms use. */
export interface FieldDefinition {
  name: string;
  type: (typeof FIELD_TYPES)[number];
  label: string;
  required?: boolean;
  default?: unknown;
  options?: string[];
  relation_type?: string;
  placeholder?: string;
  help_text?: string;
  /** Subfields of an object. Composite values can nest up to four levels. */
  children?: FieldDefinition[];
  /** Array entries share a scalar type or an object schema. */
  item?:
    | { type?: 'object'; children: FieldDefinition[] }
    | {
        type: Exclude<(typeof FIELD_TYPES)[number], 'array' | 'object' | 'blocks'>;
        children?: null;
        options?: string[];
        relation_type?: string;
      };
  /** Each entry in a blocks value selects a variant by its `type` property. */
  block_types?: BlockDefinition[];
  /** A positive limit for arrays and blocks. */
  maxItems?: number;
}

export interface BlockDefinition {
  name: string;
  label: string;
  children: FieldDefinition[];
}

export interface ContentTypeDefinition {
  /** Lower case, e.g. "product" */
  name: string;
  label: string;
  description?: string;
  icon?: string;
  fields: FieldDefinition[];
}

/** JSON Schema subset the admin renders as a settings form. */
export interface SettingsSchema {
  type: 'object';
  properties: Record<
    string,
    {
      type: 'string' | 'number' | 'integer' | 'boolean';
      title?: string;
      description?: string;
      default?: string | number | boolean;
      enum?: (string | number)[];
      format?: 'uri' | 'email' | 'textarea' | 'password';
      minimum?: number;
      maximum?: number;
      maxLength?: number;
    }
  >;
  required?: string[];
}

/**
 * A button the admin renders for this plugin. Clicking it POSTs the payload
 * of the current form to /api/ext/<slug><route> through the admin's apiFetch.
 */
export interface AdminAction {
  /** Slug-like id, unique inside the plugin: "translate" */
  id: string;
  /** Button caption in the plugin's default language */
  label: string;
  /**
   * Captions by admin interface language: { "ru": "Перевести", "de": "Übersetzen" }.
   * A language that is missing here gets `label`.
   */
  labels?: Record<string, string>;
  /** Where the button appears */
  placement: 'translation-editor' | 'content-editor' | 'media-library';
  /** Path of the plugin route to call, starting with "/" */
  route: string;
  /** Who sees the button, same levels as route auth */
  auth: RouteAuth;
}

/** plugin.json */
export interface PluginManifest {
  /** Must match the folder name: lower case letters, digits and "-" */
  slug: string;
  name: string;
  version: string;
  description?: string;
  author?: string;
  homepage?: string;
  /** Node is the default. Python handlers run in the configured Python interpreter. */
  runtime?: 'node' | 'python';
  /** Entry module relative to the plugin folder (index.js or index.py) */
  main?: string;
  /** Settings form; values are passed to every hook and route as ctx.settings */
  settings?: SettingsSchema;
  /** New content types */
  contentTypes?: ContentTypeDefinition[];
  /** Extra fields for existing content types: { "post": [ ...fields ] } */
  fields?: Record<string, FieldDefinition[]>;
  /** Buttons the admin renders in editors; see GET /api/plugins/capabilities */
  adminActions?: AdminAction[];
}

// ---------------------------------------------------------------- hooks

/** The content being saved, as a before-hook sees it. */
export interface ContentDraft {
  contentType: string;
  slug: string;
  status: 'draft' | 'published';
  fields: Record<string, unknown>;
  meta: Record<string, unknown> | null;
  /** true when the content is being created */
  isNew: boolean;
  /** Stored version before this save (null when new) */
  previous: {
    slug: string;
    status: 'draft' | 'published';
    fields: Record<string, unknown>;
  } | null;
}

/** Content as stored, passed to after-hooks and beforeDelete. */
export interface ContentRecord {
  id: string;
  content_type_id: string;
  slug: string;
  status: 'draft' | 'published';
  fields: Record<string, unknown>;
  meta: Record<string, unknown> | null;
  version: number;
  published_at: string | null;
  created_at: string;
  updated_at: string;
  created_by: string;
  updated_by: string;
}

export interface MediaRecord {
  id: string;
  filename: string;
  mime_type: string;
  size: number;
  url: string;
  folder: string | null;
  alt_text: string | null;
  uploaded_by: string;
}

/** Who triggered the call; null for anonymous requests. */
export interface PluginUser {
  id: string;
  email: string;
  role: string;
}

export interface PluginLogger {
  debug(message: string, meta?: Record<string, unknown>): void;
  info(message: string, meta?: Record<string, unknown>): void;
  warn(message: string, meta?: Record<string, unknown>): void;
  error(message: string, meta?: Record<string, unknown>): void;
}

export interface PluginContext<Settings = Record<string, unknown>> {
  plugin: { slug: string; version: string };
  settings: Settings;
  user: PluginUser | null;
  log: PluginLogger;
  /**
   * Calls the MDHAPS API (path like "/api/content/post"). In before-hooks and
   * routes it acts as the calling user; in after-hooks it is anonymous.
   */
  api: {
    fetch(path: string, init?: RequestInit): Promise<Response>;
  };
  /** Refuse the save or delete (before-hooks only); the editor sees the message. */
  reject(message: string): never;
}

/**
 * Before-hooks run inside the request, in plugin order. beforeSave may return
 * changed `fields` / `meta` (slug and status are read-only); anything else
 * returned is ignored. Throwing (or ctx.reject) stops the save.
 */
export interface BeforeHooks<S> {
  'content.beforeSave'?: (
    content: ContentDraft,
    ctx: PluginContext<S>
  ) =>
    | Promise<Partial<Pick<ContentDraft, 'fields' | 'meta'>> | void>
    | Partial<Pick<ContentDraft, 'fields' | 'meta'>>
    | void;
  'content.beforeDelete'?: (content: ContentRecord, ctx: PluginContext<S>) => Promise<void> | void;
}

/** After-hooks run after the change is committed; errors are only logged. */
export interface AfterHooks<S> {
  'content.created'?: (content: ContentRecord, ctx: PluginContext<S>) => Promise<void> | void;
  'content.updated'?: (content: ContentRecord, ctx: PluginContext<S>) => Promise<void> | void;
  'content.published'?: (content: ContentRecord, ctx: PluginContext<S>) => Promise<void> | void;
  'content.unpublished'?: (content: ContentRecord, ctx: PluginContext<S>) => Promise<void> | void;
  'content.deleted'?: (content: ContentRecord, ctx: PluginContext<S>) => Promise<void> | void;
  'media.uploaded'?: (media: MediaRecord, ctx: PluginContext<S>) => Promise<void> | void;
  'media.updated'?: (media: MediaRecord, ctx: PluginContext<S>) => Promise<void> | void;
  'media.deleted'?: (media: MediaRecord, ctx: PluginContext<S>) => Promise<void> | void;
}

export type PluginHooks<S = Record<string, unknown>> = BeforeHooks<S> & AfterHooks<S>;
export type HookName = keyof PluginHooks;

export const BEFORE_HOOKS = ['content.beforeSave', 'content.beforeDelete'] as const;
export const AFTER_HOOKS = [
  'content.created',
  'content.updated',
  'content.published',
  'content.unpublished',
  'content.deleted',
  'media.uploaded',
  'media.updated',
  'media.deleted',
] as const;

// ---------------------------------------------------------------- routes

/**
 * Who may call a route (served at /api/ext/<slug><path>):
 * public — anyone; user — any logged-in user; editor — editors and admins;
 * admin — admins.
 */
export type RouteAuth = 'public' | 'user' | 'editor' | 'admin';

export interface RouteRequest {
  method: string;
  /** Path inside the plugin, e.g. "/sitemap.xml" */
  path: string;
  /** Values of ":name" segments in the route path */
  params: Record<string, string>;
  query: Record<string, string>;
  headers: Record<string, string>;
  /** Parsed JSON body, or the raw text for other content types */
  body: unknown;
}

export interface RouteResponse {
  status?: number;
  headers?: Record<string, string>;
  /** Objects are sent as JSON, strings as they are */
  body?: unknown;
}

export interface RouteDefinition<S = Record<string, unknown>> {
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  /** "/stats", "/items/:id" */
  path: string;
  auth: RouteAuth;
  handler: (req: RouteRequest, ctx: PluginContext<S>) => Promise<RouteResponse> | RouteResponse;
}

// ---------------------------------------------------------------- definition

export interface PluginDefinition<S = Record<string, unknown>> {
  hooks?: PluginHooks<S>;
  routes?: RouteDefinition<S>[];
}

/** Typed identity helper: `module.exports = definePlugin({ hooks, routes })` */
export function definePlugin<S = Record<string, unknown>>(
  plugin: PluginDefinition<S>
): PluginDefinition<S> {
  return plugin;
}
