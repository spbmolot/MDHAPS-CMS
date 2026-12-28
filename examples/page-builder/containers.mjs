// The import API expects explicit nested field definitions. Build them from
// real variants so fixing a field at the root also fixes both container levels.
import { strict as assert } from 'node:assert';
import { readFileSync, writeFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';

const shared = ['stats', 'faq', 'quote', 'steps', 'pricing'];
const extra = ['features', 'text', 'gallery', 'cta'];

export function syncContainers(check = false) {
  for (const theme of ['default', 'studio']) {
    const studio = theme === 'studio';
    const file = new URL(studio ? '../studio/site.json' : './content-types.json', import.meta.url);
    const source = JSON.parse(readFileSync(file, 'utf8'));
    const root = (studio ? source.types : source).page.fields.find((f) => f.name === 'blocks');
    const variants = root.block_types.filter((b) => b.name !== 'container');
    const allowed = studio ? shared : [...shared, ...extra];
    const nested = variants.filter((b) => allowed.includes(b.name));
    assert.deepEqual(new Set(nested.map((b) => b.name)), new Set(allowed), theme);

    function addContainer(blocks, levels) {
      if (!levels) return blocks;
      const result = [...blocks];
      const at = result.at(-1)?.name === 'cta' ? result.length - 1 : result.length;
      result.splice(at, 0, {
        name: 'container',
        label: studio ? 'Контейнер' : 'Container',
        children: [
          {
            name: 'blocks',
            label: root.label,
            type: 'blocks',
            required: true,
            maxItems: 12,
            block_types: addContainer(nested, levels - 1),
          },
        ],
      });
      return result;
    }
    const generated = addContainer(variants, 2);
    const manifest = new URL('../../themes/' + theme + '/theme.json', import.meta.url);
    const { pageBlocks } = JSON.parse(readFileSync(manifest, 'utf8'));
    assert.deepEqual(
      generated.map((b) => b.name),
      pageBlocks,
      theme + ' pageBlocks'
    );
    if (check) {
      assert.deepEqual(
        root.block_types,
        generated,
        'Run node examples/page-builder/containers.mjs'
      );
    } else if (!isDeepStrictEqual(root.block_types, generated)) {
      root.block_types = generated;
      writeFileSync(file, JSON.stringify(source, null, 2) + '\n');
    }
  }
}

if (import.meta.main) syncContainers(process.argv.includes('--check'));
