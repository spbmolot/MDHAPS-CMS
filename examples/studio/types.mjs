import { readFileSync, writeFileSync } from 'node:fs';
import { generateDts } from '../../packages/codegen/dist/generate.js';
import { syncContainers } from '../page-builder/containers.mjs';

syncContainers(true);
const { types } = JSON.parse(readFileSync(new URL('./site.json', import.meta.url), 'utf8'));
const result = generateDts(
  Object.entries(types).map(([name, definition]) => ({ name, ...definition }))
);
const target = new URL('../../themes/studio/content.d.ts', import.meta.url);
if (process.argv.includes('--check')) {
  if (readFileSync(target, 'utf8').replaceAll('\r\n', '\n') !== result)
    throw new Error('Run node examples/studio/types.mjs');
} else {
  writeFileSync(target, result);
}
