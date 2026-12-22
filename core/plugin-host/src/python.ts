import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';

import type { PluginContext } from '@mdhaps/plugin-api';

type Context = PluginContext & { timeoutMs: number };
type Route = { method: string; path: string; auth: string };
type Definition = { hooks: string[]; routes: Route[] };
const worker = path.join(__dirname, 'python_worker.py');
const windows = process.platform === 'win32';
const local = path.resolve(
  __dirname,
  '../../../.venv',
  windows ? 'Scripts/python.exe' : 'bin/python'
);
const byteLimit = 5 * 1024 * 1024;
let active = 0;

function invoke(entry: string, request: object, ctx?: Context): Promise<unknown> {
  if (active >= 16) throw new Error('Python plugin workers are busy');
  const executable =
    process.env.PLUGIN_PYTHON || (existsSync(local) ? local : windows ? 'python' : 'python3');
  // Pass settings via stdin, never in argv or inherited application secrets.
  const env = Object.fromEntries(
    Object.entries(process.env).filter(([key]) =>
      /^(path|systemroot|windir|home|userprofile|tmp|temp|tmpdir|lang|lc_all)$/i.test(key)
    )
  );
  const child = spawn(executable, ['-I', '-B', '-X', 'utf8', worker, entry], {
    cwd: path.dirname(entry),
    windowsHide: true,
    env,
    stdio: ['pipe', 'pipe', 'ignore'],
  });
  active++;
  const abort = new AbortController();
  const timeout = ctx?.timeoutMs ?? 10000;
  let timer: NodeJS.Timeout;
  return new Promise<unknown>((resolve, reject) => {
    const fail = (error: string) => reject(new Error(error));
    timer = setTimeout(() => fail(`Python plugin timed out after ${timeout} ms`), timeout);
    child.on('error', () => fail('Python could not start, check PLUGIN_PYTHON'));
    child.on('close', () => fail('Python worker exited without a result'));
    child.stdin.on('error', () => fail('Python worker input closed'));
    const send = (data: unknown) => child.stdin.write(JSON.stringify(data) + '\n');
    let pending = '';
    let size = 0;
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', (chunk: string) => {
      size += Buffer.byteLength(chunk);
      if (size > byteLimit) return fail('Python plugin response too large');
      pending += chunk;
      const lines = pending.split('\n');
      pending = lines.pop() ?? '';
      for (const line of lines) {
        try {
          const message = JSON.parse(line);
          switch (message.kind) {
            case 'result':
              return resolve(message.value);
            case 'rejected':
              if (ctx) ctx.reject(message.message);
              return fail('Python plugin rejected discovery');
            case 'failed':
              return fail('Python plugin error: ' + message.category);
            case 'log': {
              const level: 'info' | 'warn' | 'error' | 'debug' = message.level;
              if (['info', 'warn', 'error', 'debug'].includes(level)) {
                ctx?.log[level](message.message, message.meta);
              }
              break;
            }
            case 'api': {
              if (!ctx) return fail('No API during plugin discovery');
              const headers = new Headers(message.headers);
              let body: string | undefined;
              if (message.body != null) {
                headers.set('content-type', 'application/json');
                body = JSON.stringify(message.body);
              }
              void ctx.api
                .fetch(message.path, {
                  headers,
                  body,
                  method: message.method,
                  signal: abort.signal,
                  redirect: 'error',
                })
                .then(async (response) => {
                  const text = await response.text();
                  let data: unknown = text;
                  if (text && response.headers.get('content-type')?.includes('application/json')) {
                    data = JSON.parse(text);
                  }
                  send({ status: response.status, ok: response.ok, body: data });
                })
                .catch(() => send({ error: true }));
              break;
            }
            default:
              return fail('Unknown Python worker response');
          }
        } catch (error) {
          reject(error);
        }
      }
    });
    send({
      ...request,
      context: ctx && { settings: ctx.settings, user: ctx.user, plugin: ctx.plugin },
    });
  }).finally(() => {
    active--;
    clearTimeout(timer);
    abort.abort();
    child.stdin.destroy();
    child.kill('SIGKILL');
  });
}

/** The normal loader validates the discovered hooks and HTTP route permissions. */
export async function loadPythonPlugin(entry: string, recheck?: () => void) {
  const definition = (await invoke(entry, { action: 'describe' })) as Definition;
  return {
    hooks: Object.fromEntries(
      definition.hooks.map((name) => [
        name,
        (payload: unknown, ctx: Context) => {
          recheck?.();
          return invoke(entry, { action: 'hook', name, payload }, ctx);
        },
      ])
    ),
    routes: definition.routes.map((route, index) => ({
      ...route,
      handler: (payload: unknown, ctx: Context) => {
        recheck?.();
        return invoke(entry, { action: 'route', route, index, payload }, ctx);
      },
    })),
  };
}
