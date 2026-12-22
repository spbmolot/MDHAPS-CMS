#!/usr/bin/env node
/* eslint-disable @typescript-eslint/no-var-requires */

const { spawn, spawnSync } = require('node:child_process');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const { setTimeout: pause } = require('node:timers/promises');
const { parseEnv } = require('node:util');

const root = __dirname.replace(/^[a-z]:/, (drive) => drive.toUpperCase());
const api = path.join(root, 'core/api');
const windows = process.platform === 'win32';
const python = path.join(root, '.venv', windows ? 'Scripts/python.exe' : 'bin/python');
const host = '127.0.0.1';
const children = new Set();
let stopping = false;

function stop(code) {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of children) {
    if (!child.pid || child.exitCode !== null) continue;
    if (windows) {
      // Next.js starts a server subprocess. Stop only this launcher's own trees.
      spawnSync('taskkill.exe', ['/pid', String(child.pid), '/t', '/f'], {
        windowsHide: true,
        stdio: 'ignore',
      });
    } else {
      try {
        process.kill(-child.pid, 'SIGTERM');
      } catch (error) {
        if (error.code !== 'ESRCH') throw error;
      }
    }
  }
}

function launch(name, command, args, cwd, env) {
  const child = spawn(command, args, {
    cwd,
    env,
    windowsHide: true,
    detached: !windows,
    stdio: 'inherit',
  });
  children.add(child);
  child.on('error', (error) => {
    console.error(name, error.message);
    stop(1);
  });
  child.on('exit', (code, signal) => {
    children.delete(child);
    if (!stopping) {
      console.error(name + ' stopped (' + (signal || code) + ').');
      stop(code || 1);
    }
  });
}

async function available(port) {
  await new Promise((resolve, reject) => {
    const socket = net.createServer();
    socket.once('error', () => reject(new Error('Port unavailable on ' + host + ' — ' + port)));
    socket.listen(port, host, () => socket.close(resolve));
  });
}

function application(dir, port) {
  const cwd = path.join(root, dir);
  const next = path.join(cwd, 'node_modules/next/dist/bin/next');
  if (!fs.existsSync(next)) throw new Error('Missing Next.js in ' + dir + '. Run node install.js.');
  return { cwd, next, port: Number(port) };
}

function themeEndpoints(theme, port) {
  // Override both dotenv and shell values after a theme or port switch.
  const base = 'http://' + host + ':' + port + '/api/';
  return {
    THEME_RUNTIME_URL: base + 'theme-runtime',
    THEME_REVALIDATE_URL: theme === 'studio' ? '' : base + 'revalidate',
  };
}

async function start() {
  const flags = process.argv.slice(2);
  if (flags.includes('--help')) {
    console.log('node start.js [--check]   Local development on 127.0.0.1');
    return;
  }
  if (flags.some((flag) => flag !== '--check')) throw new Error('Use node start.js [--check]');
  const dotenv = path.join(api, '.env');
  if (
    ![dotenv, python, path.join(root, 'packages/sdk/dist/index.js')].every((file) =>
      fs.existsSync(file)
    )
  ) {
    throw new Error('Missing local configuration or dependencies. Run node install.js first.');
  }
  const [major, minor] = process.versions.node.split('.').map(Number);
  if (typeof parseEnv !== 'function' || major !== 24 || minor < 24) {
    throw new Error('Use Node.js >=24.24.0 and <25.');
  }
  const settings = parseEnv(fs.readFileSync(dotenv, 'utf8'));
  if (settings.ENVIRONMENT && settings.ENVIRONMENT !== 'development') {
    throw new Error('This launcher is for development only.');
  }
  const themeFile = path.join(root, 'config/theme-settings.json');
  const theme = fs.existsSync(themeFile)
    ? JSON.parse(fs.readFileSync(themeFile, 'utf8')).active || 'default'
    : 'default';
  if (!/^[a-z0-9_-]+$/i.test(theme)) throw new Error('Invalid active theme.');
  const apiPort = Number(process.env.API_PORT || settings.API_PORT || 8020);
  const admin = application('core/admin', process.env.ADMIN_PORT || 3011);
  const site = application(
    'themes/' + theme,
    process.env.THEME_PORT || (theme === 'studio' ? 3012 : 3010)
  );
  const ports = [apiPort, admin.port, site.port];
  if (
    new Set(ports).size !== 3 ||
    !ports.every((p) => Number.isInteger(p) && p > 0 && p <= 65535)
  ) {
    throw new Error('API_PORT, ADMIN_PORT and THEME_PORT must be distinct ports (1 to 65535).');
  }
  await Promise.all(ports.map(available));
  const base = Object.fromEntries(
    Object.entries(process.env).filter(
      ([key]) =>
        !/^(MDHAPS_|DATABASE_URL$|REDIS_URL$|SECRET_KEY$|JWT_SECRET_KEY$|ADMIN_BASE_PATH$|REVALIDATE_SECRET$)/i.test(
          key
        )
    )
  );
  const origins = (values) =>
    JSON.stringify(
      values.flatMap((port) => ['http://127.0.0.1:' + port, 'http://localhost:' + port])
    );
  const apiEnv = {
    ...base,
    ...settings,
    ENVIRONMENT: 'development',
    PYTHONIOENCODING: 'utf-8',
    API_PORT: String(apiPort),
    CORS_ORIGINS: origins([admin.port, site.port]),
    ADMIN_ORIGINS: origins([admin.port]),
    APPEARANCE_ORIGINS: origins([site.port]),
    ...themeEndpoints(theme, site.port),
  };
  const probe = spawnSync(
    python,
    [
      '-B',
      '-c',
      'from app.config import Settings\nfrom redis import Redis\n' +
        's=Settings()\nwith Redis.from_url(s.redis_url, socket_connect_timeout=4, socket_timeout=4) as r: r.ping()',
    ],
    { cwd: api, env: apiEnv, windowsHide: true, stdio: 'ignore', timeout: 20000 }
  );
  if (probe.status !== 0) {
    throw new Error(
      'Check core/api/.env, Python dependencies and Redis. For bundled Redis run docker compose up -d --wait redis.'
    );
  }
  if (flags.includes('--check')) {
    console.log('Local dependencies, ports, API settings and Redis OK.');
    return;
  }

  process.on('SIGINT', () => stop(0));
  process.on('SIGTERM', () => stop(0));
  const origin = 'http://' + host + ':' + apiPort;
  launch(
    'API',
    python,
    ['-m', 'uvicorn', 'app.main:app', '--host', host, '--port', String(apiPort)],
    api,
    apiEnv
  );
  const deadline = Date.now() + 60000;
  while (!stopping) {
    const healthy = await fetch(origin + '/api/health/editorial', {
      signal: AbortSignal.timeout(2000),
    })
      .then((res) => res.ok)
      .catch(() => false);
    if (healthy) break;
    if (Date.now() > deadline) throw new Error('API editorial readiness timed out.');
    await pause(500);
  }
  if (stopping) return;

  for (const app of [admin, site]) {
    launch(
      app === admin ? 'Admin' : 'Site',
      process.execPath,
      [app.next, 'dev', '--webpack', '--hostname', host, '--port', String(app.port)],
      app.cwd,
      {
        ...base,
        NODE_ENV: 'development',
        PORT: String(app.port),
        NEXT_PUBLIC_API_URL: origin,
        MDHAPS_API_URL: origin + '/api',
        ...(app === site ? { REVALIDATE_SECRET: settings.REVALIDATE_SECRET || '' } : {}),
      }
    );
  }
  console.log(
    'Admin http://' + host + ':' + admin.port + '   Site http://' + host + ':' + site.port
  );
  console.log('API ' + origin + '/api/health/editorial   Ctrl+C to stop');
}

if (require.main === module) {
  start().catch((error) => {
    console.error(error.message);
    stop(1);
  });
}

module.exports = { themeEndpoints };
