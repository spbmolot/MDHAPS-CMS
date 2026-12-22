/**
 * MDHAPS plugin host: loads the plugins from PLUGINS_DIR and runs their hooks
 * and routes when the API asks. Plugins are read at start; after adding or
 * updating one, restart this service.
 *
 * Environment:
 *   PLUGIN_HOST_SECRET   required, the same value as in core/api/.env
 *   PLUGINS_DIR          default: <repo root>/plugins
 *   NODE_ENV             production requires PLUGINS_DIR/approved.json
 *   PLUGIN_HOST_HOST     default: 127.0.0.1
 *   PLUGIN_HOST_PORT     default: 8030
 *   MDHAPS_API_URL       API base for ctx.api (default: http://127.0.0.1:8020/api)
 *   PLUGIN_TIMEOUT_MS    time limit for one handler (default: 5000)
 */
import path from 'node:path';

import { ApprovalError } from './approvals';
import { loadPlugins } from './loader';
import { PluginRunner } from './runner';
import { createHostServer } from './server';

function log(entry: Record<string, unknown>) {
  process.stdout.write(JSON.stringify({ time: new Date().toISOString(), ...entry }) + '\n');
}

async function main() {
  const secret = process.env.PLUGIN_HOST_SECRET;
  if (!secret || secret.length < 16) {
    log({
      level: 'error',
      message: 'PLUGIN_HOST_SECRET is not set (16+ characters, same as in core/api/.env)',
    });
    process.exit(1);
  }
  const pluginsDir = path.resolve(
    process.env.PLUGINS_DIR || path.join(__dirname, '..', '..', '..', 'plugins')
  );
  const host = process.env.PLUGIN_HOST_HOST || '127.0.0.1';
  const port = Number(process.env.PLUGIN_HOST_PORT || 8030);
  // ctx.api.fetch takes paths like "/api/content/post": keep only the origin
  const apiOrigin = (process.env.MDHAPS_API_URL || 'http://127.0.0.1:8020/api')
    .replace(/\/+$/, '')
    .replace(/\/api$/, '');

  const plugins = await loadPlugins(pluginsDir, (message) => log({ level: 'warn', message }));
  for (const plugin of plugins) {
    if (plugin.error) log({ level: 'error', plugin: plugin.slug, message: plugin.error });
    else log({ level: 'info', plugin: plugin.slug, message: `loaded ${plugin.manifest.version}` });
  }
  const runner = new PluginRunner(plugins, {
    apiOrigin,
    timeoutMs: Number(process.env.PLUGIN_TIMEOUT_MS || 5000),
    routeTimeoutMs: Number(process.env.PLUGIN_ROUTE_TIMEOUT_MS || 120000),
    log,
  });

  createHostServer(() => runner, secret).listen(port, host, () => {
    log({
      level: 'info',
      message: `plugin host on http://${host}:${port}, ${plugins.length} plugin(s) from ${pluginsDir}`,
    });
  });
}

main().catch((e) => {
  const message =
    e instanceof ApprovalError
      ? e.message
      : process.env.NODE_ENV === 'production'
        ? 'Plugin host startup failed. Check PLUGINS_DIR and file permissions.'
        : ((e as Error).stack ?? String(e));
  log({ level: 'error', message });
  process.exit(1);
});
