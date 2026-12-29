import { timingSafeEqual } from 'node:crypto';
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';

import { AFTER_HOOKS, BEFORE_HOOKS } from '@mdhaps/plugin-api';

import type { LoadedPlugin } from './loader';
import type { Caller, PluginCall, PluginRunner } from './runner';

const MAX_BODY_BYTES = 5 * 1024 * 1024;

class HttpError extends Error {
  constructor(
    readonly status: number,
    message: string
  ) {
    super(message);
  }
}

function send(res: ServerResponse, status: number, body: unknown) {
  const text = JSON.stringify(body);
  res.writeHead(status, {
    'content-type': 'application/json',
    'content-length': Buffer.byteLength(text),
  });
  res.end(text);
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of req) {
    size += (chunk as Buffer).length;
    if (size > MAX_BODY_BYTES) throw new HttpError(413, 'request body too large');
    chunks.push(chunk as Buffer);
  }
  if (!size) return {};
  try {
    const data = JSON.parse(Buffer.concat(chunks).toString('utf8'));
    if (data && typeof data === 'object' && !Array.isArray(data)) return data;
  } catch {
    // reported below
  }
  throw new HttpError(400, 'body must be a JSON object');
}

function secretMatches(given: string | undefined, secret: string): boolean {
  const a = Buffer.from(given ?? '');
  const b = Buffer.from(secret);
  return a.length === b.length && timingSafeEqual(a, b);
}

/** What the API needs to know about a plugin, without the code. */
export function describe(plugin: LoadedPlugin) {
  const { manifest } = plugin;
  return {
    slug: plugin.slug,
    name: manifest.name,
    version: manifest.version,
    ...(manifest.requires !== undefined && { requires: manifest.requires }),
    ...(manifest.mdhapsVersion !== undefined && { mdhapsVersion: manifest.mdhapsVersion }),
    ...(plugin.errorCode && { errorCode: plugin.errorCode }),
    description: manifest.description ?? null,
    author: manifest.author ?? null,
    homepage: manifest.homepage ?? null,
    settings: manifest.settings ?? null,
    contentTypes: manifest.contentTypes ?? [],
    fields: manifest.fields ?? {},
    adminActions: manifest.adminActions ?? [],
    hooks: Object.keys(plugin.hooks),
    routes: plugin.routes.map(({ method, path, auth }) => ({ method, path, auth })),
    error: plugin.error ?? null,
  };
}

function parseCalls(value: unknown): PluginCall[] {
  if (!Array.isArray(value)) throw new HttpError(400, 'plugins must be a list');
  return value.map((item) => {
    if (!item || typeof item.slug !== 'string')
      throw new HttpError(400, 'plugins[].slug is required');
    return { slug: item.slug, settings: item.settings ?? {} };
  });
}

function parseCaller(body: Record<string, unknown>): Caller {
  return {
    user: (body.user as Caller['user']) ?? null,
    token: typeof body.token === 'string' ? body.token : null,
  };
}

/**
 * The API talks to the host over HTTP on 127.0.0.1 with a shared secret
 * (X-Plugin-Host-Secret):
 *   GET  /health
 *   GET  /plugins                 installed plugins, their hooks, routes and manifests
 *   POST /hooks/<hook>            {plugins: [{slug, settings}], payload, user, token}
 *   POST /routes/<slug>           {settings, request: {method, path, query, headers, body}, user, token}
 */
export function createHostServer(getRunner: () => PluginRunner, secret: string): Server {
  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? '/', 'http://plugin-host');
      if (req.method === 'GET' && url.pathname === '/health') {
        return send(res, 200, { status: 'ok', plugins: getRunner().plugins.length });
      }
      if (!secretMatches(req.headers['x-plugin-host-secret'] as string | undefined, secret)) {
        throw new HttpError(401, 'invalid or missing X-Plugin-Host-Secret');
      }
      const runner = getRunner();

      if (req.method === 'GET' && url.pathname === '/plugins') {
        return send(res, 200, runner.plugins.map(describe));
      }

      const hookMatch = url.pathname.match(/^\/hooks\/([a-zA-Z.]+)$/);
      if (req.method === 'POST' && hookMatch) {
        const hook = hookMatch[1];
        const body = await readJson(req);
        const calls = parseCalls(body.plugins);
        const payload = (body.payload ?? {}) as Record<string, unknown>;
        if ((BEFORE_HOOKS as readonly string[]).includes(hook)) {
          return send(res, 200, await runner.runBefore(hook, calls, payload, parseCaller(body)));
        }
        if ((AFTER_HOOKS as readonly string[]).includes(hook)) {
          return send(res, 200, {
            results: await runner.runAfter(hook, calls, payload, parseCaller(body)),
          });
        }
        throw new HttpError(404, `unknown hook "${hook}"`);
      }

      const routeMatch = url.pathname.match(/^\/routes\/([a-z0-9-]+)$/);
      if (req.method === 'POST' && routeMatch) {
        const body = await readJson(req);
        const request = (body.request ?? {}) as Record<string, unknown>;
        if (typeof request.method !== 'string' || typeof request.path !== 'string') {
          throw new HttpError(400, 'request.method and request.path are required');
        }
        const result = await runner.runRoute(
          { slug: routeMatch[1], settings: (body.settings as Record<string, unknown>) ?? {} },
          {
            method: request.method,
            path: request.path,
            query: (request.query as Record<string, string>) ?? {},
            headers: (request.headers as Record<string, string>) ?? {},
            body: request.body ?? null,
          },
          parseCaller(body)
        );
        return send(res, 200, result);
      }

      throw new HttpError(404, 'not found');
    } catch (e) {
      if (e instanceof HttpError) return send(res, e.status, { detail: e.message });
      return send(res, 500, { detail: 'Plugin host error' });
    }
  });
}
