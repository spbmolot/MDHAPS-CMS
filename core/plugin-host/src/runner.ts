import type {
  PluginContext,
  PluginLogger,
  PluginUser,
  RouteRequest,
  SettingsSchema,
} from '@mdhaps/plugin-api';

import { type LoadedPlugin, matchRoute } from './loader';

export interface HostOptions {
  /** MDHAPS API origin for ctx.api.fetch, e.g. http://127.0.0.1:8020 */
  apiOrigin: string;
  /** Time limit for one plugin handler */
  timeoutMs: number;
  /** Routes may wait for inference. Hooks still use the short deadline. */
  routeTimeoutMs?: number;
  log: (entry: Record<string, unknown>) => void;
}

/** Which plugins to run and with which settings (the API decides: enabled ones, in order). */
export interface PluginCall {
  slug: string;
  settings?: Record<string, unknown>;
}

/** Who the API says made the request; token lets ctx.api act as that user. */
export interface Caller {
  user?: PluginUser | null;
  token?: string | null;
}

export class RejectError extends Error {}

class TimeoutError extends Error {}

function failureMessage(error: unknown): string {
  if (process.env.NODE_ENV === 'production' && !(error instanceof TimeoutError)) {
    return 'Plugin handler failed';
  }
  return error instanceof Error ? error.message : 'Plugin handler failed';
}

export type BeforeResult =
  | { ok: true; payload: Record<string, unknown> }
  | { ok: false; kind: 'rejected' | 'failed'; plugin: string; message: string };

export interface AfterResult {
  slug: string;
  ok: boolean;
  error?: string;
}

export interface RouteResult {
  status: number;
  headers: Record<string, string>;
  body: string;
}

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  let timer: NodeJS.Timeout;
  return Promise.race([
    promise,
    new Promise<T>((_, reject) => {
      timer = setTimeout(() => reject(new TimeoutError(`timed out after ${ms} ms`)), ms);
    }),
  ]).finally(() => clearTimeout(timer));
}

/** Defaults from the settings schema, overridden by the saved values. */
export function effectiveSettings(
  schema: SettingsSchema | undefined,
  saved: Record<string, unknown> = {}
) {
  const settings: Record<string, unknown> = {};
  for (const [key, prop] of Object.entries(schema?.properties ?? {})) {
    if (prop.default !== undefined) settings[key] = prop.default;
  }
  return { ...settings, ...saved };
}

export class PluginRunner {
  private readonly bySlug: Map<string, LoadedPlugin>;

  constructor(
    readonly plugins: LoadedPlugin[],
    private readonly options: HostOptions
  ) {
    this.bySlug = new Map(plugins.map((p) => [p.slug, p]));
  }

  private context(
    plugin: LoadedPlugin,
    call: PluginCall,
    caller: Caller,
    route = false
  ): PluginContext {
    const { apiOrigin, log } = this.options;
    const logger = (level: string) => (message: string, meta?: Record<string, unknown>) => {
      // Messages and arbitrary metadata can include request bodies, settings or tokens.
      if (process.env.NODE_ENV === 'production') {
        log({ level, plugin: plugin.slug, message: 'Plugin log event' });
      } else {
        log({ ...meta, level, plugin: plugin.slug, message });
      }
    };
    const logApi: PluginLogger = {
      debug: logger('debug'),
      info: logger('info'),
      warn: logger('warn'),
      error: logger('error'),
    };
    const context = {
      plugin: { slug: plugin.slug, version: plugin.manifest.version },
      settings: effectiveSettings(plugin.manifest.settings, call.settings),
      user: caller.user ?? null,
      log: logApi,
      api: {
        fetch(apiPath: string, init: RequestInit = {}) {
          if (!apiPath.startsWith('/'))
            throw new Error('ctx.api.fetch: the path must start with "/"');
          const headers = new Headers(init.headers);
          if (caller.token) headers.set('Authorization', `Bearer ${caller.token}`);
          return fetch(`${apiOrigin}${apiPath}`, { ...init, headers });
        },
      },
      reject(message: string): never {
        throw new RejectError(String(message));
      },
    } satisfies PluginContext;
    return Object.assign(context, {
      timeoutMs: (route && this.options.routeTimeoutMs) || this.options.timeoutMs,
    });
  }

  private plugin(slug: string): LoadedPlugin {
    const plugin = this.bySlug.get(slug);
    if (!plugin) throw new Error(`plugin "${slug}" is not installed`);
    if (plugin.error) throw new Error(`plugin "${slug}" failed to load: ${plugin.error}`);
    return plugin;
  }

  /**
   * content.beforeSave / content.beforeDelete: plugins run one after another;
   * beforeSave may replace `fields` and `meta`. The first rejection or error stops the chain.
   */
  async runBefore(
    hook: string,
    calls: PluginCall[],
    payload: Record<string, unknown>,
    caller: Caller
  ): Promise<BeforeResult> {
    let current = { ...payload };
    for (const call of calls) {
      let plugin: LoadedPlugin;
      try {
        plugin = this.plugin(call.slug);
      } catch (e) {
        return { ok: false, kind: 'failed', plugin: call.slug, message: (e as Error).message };
      }
      const handler = plugin.hooks[hook];
      if (!handler) continue;
      try {
        const snapshot = structuredClone(current);
        const result = await withTimeout(
          Promise.resolve(handler(snapshot, this.context(plugin, call, caller))),
          this.options.timeoutMs
        );
        if (hook === 'content.beforeSave' && result && typeof result === 'object') {
          const changes = result as Record<string, unknown>;
          if (
            changes.fields &&
            typeof changes.fields === 'object' &&
            !Array.isArray(changes.fields)
          ) {
            current = { ...current, fields: changes.fields };
          }
          if (
            changes.meta === null ||
            (changes.meta && typeof changes.meta === 'object' && !Array.isArray(changes.meta))
          ) {
            current = { ...current, meta: changes.meta };
          }
        }
      } catch (e) {
        if (e instanceof RejectError) {
          return { ok: false, kind: 'rejected', plugin: call.slug, message: e.message };
        }
        this.options.log({
          level: 'error',
          plugin: call.slug,
          hook,
          message: failureMessage(e),
        });
        return { ok: false, kind: 'failed', plugin: call.slug, message: failureMessage(e) };
      }
    }
    return { ok: true, payload: current };
  }

  /** After-hooks: every plugin runs even if another fails; failures are reported, not thrown. */
  async runAfter(
    hook: string,
    calls: PluginCall[],
    payload: Record<string, unknown>,
    caller: Caller
  ) {
    const results: AfterResult[] = [];
    for (const call of calls) {
      try {
        const plugin = this.plugin(call.slug);
        const handler = plugin.hooks[hook];
        if (!handler) continue;
        await withTimeout(
          Promise.resolve(handler(structuredClone(payload), this.context(plugin, call, caller))),
          this.options.timeoutMs
        );
        results.push({ slug: call.slug, ok: true });
      } catch (e) {
        this.options.log({
          level: 'error',
          plugin: call.slug,
          hook,
          message: failureMessage(e),
        });
        results.push({ slug: call.slug, ok: false, error: failureMessage(e) });
      }
    }
    return results;
  }

  /** A plugin route; errors become a 500 without internal details (they are logged). */
  async runRoute(
    call: PluginCall,
    request: Omit<RouteRequest, 'params'>,
    caller: Caller
  ): Promise<RouteResult> {
    const json = (status: number, body: unknown): RouteResult => ({
      status,
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body),
    });
    let plugin: LoadedPlugin;
    try {
      plugin = this.plugin(call.slug);
    } catch (e) {
      return json(503, { detail: (e as Error).message });
    }

    for (const route of plugin.routes) {
      const params = matchRoute(route, request.method, request.path);
      if (!params) continue;
      try {
        const response = await withTimeout(
          Promise.resolve(
            route.handler({ ...request, params }, this.context(plugin, call, caller, true))
          ),
          this.options.routeTimeoutMs ?? this.options.timeoutMs
        );
        const {
          status = 200,
          headers = {},
          body,
        } = (response ?? {}) as {
          status?: number;
          headers?: Record<string, string>;
          body?: unknown;
        };
        const lower = Object.fromEntries(
          Object.entries(headers).map(([k, v]) => [k.toLowerCase(), String(v)])
        );
        if (body === undefined || body === null) return { status, headers: lower, body: '' };
        if (typeof body === 'string') {
          return {
            status,
            headers: { 'content-type': 'text/plain; charset=utf-8', ...lower },
            body,
          };
        }
        return {
          status,
          headers: { 'content-type': 'application/json', ...lower },
          body: JSON.stringify(body),
        };
      } catch (e) {
        this.options.log({
          level: 'error',
          plugin: call.slug,
          route: route.path,
          message: failureMessage(e),
        });
        return json(500, { detail: 'Plugin error' });
      }
    }
    return json(404, { detail: 'Not found' });
  }
}
