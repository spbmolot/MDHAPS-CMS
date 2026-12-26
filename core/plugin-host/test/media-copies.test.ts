import { createRequire } from 'node:module';
import path from 'node:path';

import { expect, it } from 'vitest';

const loadPlugin = createRequire(path.join(__dirname, 'media-copies.test.ts'));

type Route = {
  auth: string;
  method: string;
  path: string;
  handler: (req: { body: unknown }) => Promise<{ status?: number; body: unknown }>;
};

function action(slug: string) {
  const dir = '../../../examples/plugins/' + slug;
  const { routes }: { routes: Route[] } = loadPlugin(dir + '/index.js');
  const { adminActions } = loadPlugin(dir + '/plugin.json');
  const [route] = routes;
  expect(route).toMatchObject({ method: 'POST', auth: 'editor', path: adminActions[0].route });
  expect(adminActions[0]).toMatchObject({ auth: 'editor', placement: 'media-library' });
  return (body: unknown) => route.handler({ body });
}

it('plans a legible watermark in output pixels for panoramas', async () => {
  const stamp = action('watermark');
  const input = { width: 20000, height: 100, text: ' © Мастер ' };
  expect((await stamp(input)).body).toEqual({ signature: '© Мастер', fontSize: 12, padding: 6 });
  for (const change of [
    { width: 63 },
    { width: 100000 },
    { height: 1201 },
    { text: ' ' },
    { text: 'a'.repeat(65) },
    { text: 'A\u202eB' },
  ]) {
    expect((await stamp({ ...input, ...change })).status).toBe(400);
  }
});

it('approves only non-empty, whole-pixel rectangles inside the photo', async () => {
  const redact = action('photo-redaction');
  const photo = { width: 6000, height: 4000 };
  const area = { left: 0, top: 0, right: 6000, bottom: 4000 };
  expect((await redact({ ...photo, areas: [area] })).body).toEqual({
    approved: 1,
    fill: '#000000',
  });
  for (const change of [{ left: -1 }, { top: 0.5 }, { right: 6001 }, { bottom: 0 }]) {
    expect((await redact({ ...photo, areas: [area, { ...area, ...change }] })).status).toBe(400);
  }
  expect((await redact({ ...photo, areas: [] })).status).toBe(400);
  expect((await redact({ ...photo, height: 4001, areas: [area] })).status).toBe(400);
});
