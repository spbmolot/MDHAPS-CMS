/* eslint-disable @typescript-eslint/no-var-requires */
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const { test } = require('node:test');

// Only resolve Compose models. No daemon, project .env or running services required.
const cwd = path.resolve(__dirname, '../..');
const skip =
  spawnSync('docker', ['compose', 'version']).status !== 0 && 'Docker Compose unavailable';
const monitoring = 'infra/docker/docker-compose.observability.yml';
const local = 'docker-compose.yml';

function config(file, variables = {}) {
  return spawnSync('docker', ['compose', '-f', file, 'config', '--format', 'json'], {
    cwd,
    encoding: 'utf8',
    env: {
      ...process.env,
      COMPOSE_DISABLE_ENV_FILE: '1',
      COMPOSE_ENV_FILES: undefined,
      CLICKHOUSE_PASSWORD: undefined,
      GF_SECURITY_ADMIN_PASSWORD: undefined,
      ...variables,
    },
  });
}

function services(file, variables) {
  const result = config(file, variables);
  assert.equal(result.status, 0, result.stderr);
  const model = JSON.parse(result.stdout).services;
  for (const service of Object.values(model)) {
    for (const port of service.ports ?? []) assert.equal(port.host_ip, '127.0.0.1');
  }
  return model;
}

test('Redis can start independently and ClickHouse has no built-in password', { skip }, () => {
  const { redis, clickhouse } = services(local);
  assert.equal(Number(redis.ports[0].published), 6381);
  assert.ok(!clickhouse.environment.CLICKHOUSE_PASSWORD);
  assert.match(clickhouse.entrypoint.join(' '), /CLICKHOUSE_PASSWORD:\?/);
  const env = { CLICKHOUSE_PASSWORD: 'compose-test-only' };
  assert.equal(
    services(local, env).clickhouse.environment.CLICKHOUSE_PASSWORD,
    env.CLICKHOUSE_PASSWORD
  );
});

test(
  'monitoring requires an explicit Grafana password and only exposes local ports',
  { skip },
  () => {
    const result = config(monitoring, { GF_SECURITY_ADMIN_PASSWORD: '' });
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /GF_SECURITY_ADMIN_PASSWORD/);
    const env = { GF_SECURITY_ADMIN_PASSWORD: 'compose-test-only' };
    assert.equal(
      services(monitoring, env).grafana.environment.GF_SECURITY_ADMIN_PASSWORD,
      env.GF_SECURITY_ADMIN_PASSWORD
    );
  }
);
