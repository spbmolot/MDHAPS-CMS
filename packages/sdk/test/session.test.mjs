import { strict as assert } from 'node:assert';
import { test } from 'node:test';
import { MDHAPSClient } from '../dist/index.mjs';

const response = (value, status = 200) =>
  new Response(JSON.stringify(value), { status, headers: { 'content-type': 'application/json' } });

function fixture(t, onRefresh, onRequest) {
  const original = globalThis.fetch;
  t.after(() => {
    globalThis.fetch = original;
  });
  globalThis.fetch = async (req) =>
    req.url.endsWith('/auth/refresh')
      ? onRefresh(await req.json())
      : onRequest(req.headers.get('authorization'));
  return new MDHAPSClient({
    apiUrl: 'https://cms.invalid/api',
    accessToken: 'old',
    refreshToken: 'single',
  });
}

const pair = { access_token: 'new', refresh_token: 'next' };

test('one refresh for concurrent and late 401 responses', async (t) => {
  let refreshes = 0;
  let requests = 0;
  let release;
  const slow = new Promise((resolve) => {
    release = resolve;
  });
  const client = fixture(
    t,
    ({ refresh_token }) => {
      refreshes++;
      assert.equal(refresh_token, 'single');
      return response(pair);
    },
    async (auth) => {
      if (auth === 'Bearer new') return response({ id: 'user' });
      if (++requests === 3) await slow;
      return response({}, 401);
    }
  );
  const first = client.getMe();
  const second = client.getMe();
  const third = client.getMe();
  await Promise.all([first, second]);
  release();
  assert.equal((await third).id, 'user');
  assert.equal((await client.getMe()).id, 'user');
  assert.equal(refreshes, 1);
  assert.equal(requests, 3);
});

test('a failing replay does not recurse', async (t) => {
  let calls = 0;
  const client = fixture(
    t,
    () => response(pair),
    () => response({}, ++calls < 3 ? 401 : 200)
  );
  await assert.rejects(client.getMe(), { name: 'HTTPError' });
  assert.equal(calls, 2);
});

for (const code of [200, 401]) {
  test('a late refresh (' + code + ') cannot replace another session', async (t) => {
    let release;
    const gate = new Promise((resolve) => {
      release = resolve;
    });
    let started;
    const refreshing = new Promise((resolve) => {
      started = resolve;
    });
    const client = fixture(
      t,
      async () => {
        started();
        await gate;
        return response(pair, code);
      },
      (auth) => (auth === 'Bearer other' ? response({ id: 'other' }) : response({}, 401))
    );
    const previous = client.getMe();
    await refreshing;
    client.setTokens('other', 'another');
    release();
    await assert.rejects(previous);
    assert.equal((await client.getMe()).id, 'other');
  });
}
