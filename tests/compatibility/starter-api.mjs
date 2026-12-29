// This harness never targets an existing site. Every run has a new Redis and SQLite database.
import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { once } from 'node:events';
import { createServer } from 'node:net';
import { join, resolve } from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';

const secret = () => randomBytes(32).toString('hex');
const host = '127.0.0.1';

export async function freePort() {
  const server = createServer().listen(0, host);
  await once(server, 'listening');
  const port = server.address().port;
  await new Promise((resolve) => server.close(resolve));
  return String(port);
}

export async function running(command, args, options, url, test) {
  const child = spawn(command, args, { ...options, stdio: 'inherit', windowsHide: true });
  const exit = once(child, 'exit');
  try {
    for (let i = 0; i < 180; i++) {
      if (child.exitCode !== null) throw new Error('Server exited before ' + url);
      const response = await fetch(url, { signal: AbortSignal.timeout(4000) }).catch(() => null);
      if (response) {
        await response.body?.cancel();
        assert.equal(response.status, 200, url);
        return await test();
      }
      await pause(500);
    }
    throw new Error('Server did not start: ' + url);
  } finally {
    child.kill();
    await exit;
  }
}

export async function withApi(work, themes, sitePort, test) {
  const python = process.env.MDHAPS_TEST_PYTHON || 'python';
  const port = await freePort();
  const url = 'http://' + host + ':' + port + '/api';
  const password = secret();
  const container = execFileSync(
    'docker',
    [
      'run',
      '--detach',
      '-p',
      host + '::6379',
      '-e',
      'REDIS_PASSWORD',
      'redis:7-alpine',
      'sh',
      '-ec',
      'exec redis-server --requirepass "$REDIS_PASSWORD"',
    ],
    { env: { ...process.env, REDIS_PASSWORD: password }, encoding: 'utf8' }
  ).trim();
  assert.match(container, /^[a-f0-9]{64}$/);
  try {
    const redisPort = execFileSync('docker', ['port', container, '6379'], { encoding: 'utf8' })
      .trim()
      .split(':')
      .at(-1);
    const env = Object.fromEntries(
      Object.entries(process.env).filter(([key]) =>
        /^(path|home|userprofile|systemroot|windir|temp|tmp|localappdata|appdata|programfiles|programdata|comspec|pathext|homedrive|homepath)$/i.test(
          key
        )
      )
    );
    const options = {
      cwd: resolve('core/api'),
      env: {
        ...env,
        PYTHONUTF8: '1',
        ENVIRONMENT: 'development',
        CONFIG_DIR: join(work, 'config'),
        UPLOADS_DIR: join(work, 'uploads'),
        BACKUPS_DIR: join(work, 'backups'),
        FLEET_DIR: '',
        THEMES_DIR: themes,
        SECRET_KEY: secret(),
        JWT_SECRET_KEY: secret(),
        DATABASE_URL: 'sqlite+aiosqlite:///' + join(work, 'site.sqlite').replaceAll('\\', '/'),
        REDIS_URL: 'redis://:' + password + '@' + host + ':' + redisPort + '/0',
        CLICKHOUSE_HOST: '',
        OTEL_EXPORTER_OTLP_ENDPOINT: '',
        PLUGIN_HOST_URL: '',
        SEARCH_ENABLED: 'false',
        MEILISEARCH_URL: '',
        THEME_REVALIDATE_URL: '',
        THEME_RUNTIME_URL: 'http://' + host + ':' + sitePort + '/api/theme-runtime',
      },
    };
    const credentials = { email: 'author@example.org', password: secret() };
    execFileSync(
      python,
      [
        'app/db/init_db.py',
        '--admin-email',
        credentials.email,
        '--admin-password=' + credentials.password,
      ],
      { ...options, stdio: 'inherit' }
    );
    await running(
      python,
      ['-m', 'uvicorn', 'app.main:app', '--host', host, '--port', port, '--log-level', 'warning'],
      options,
      url + '/health',
      async () => {
        let token;
        async function api(path, method = 'GET', body, status) {
          const response = await fetch(url + path, {
            method,
            headers: {
              Connection: 'close',
              'Content-Type': 'application/json',
              ...(token ? { Authorization: 'Bearer ' + token } : {}),
            },
            body: JSON.stringify(body),
          }).catch((error) => {
            throw new Error(method + ' ' + path + ' failed', { cause: error });
          });
          const raw = await response.text();
          assert.ok(
            status ? response.status === status : response.ok,
            method + ' ' + path + ' ' + response.status + ' ' + raw.slice(0, 350)
          );
          return raw ? JSON.parse(raw) : null;
        }
        token = (await api('/auth/login', 'POST', credentials)).access_token;
        assert.ok(token);
        await test(url, api, token);
      }
    );
  } finally {
    execFileSync('docker', ['rm', '-fv', container]);
  }
}
