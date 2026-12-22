import { copyFile } from 'node:fs/promises';
import { join } from 'node:path';

import { defineConfig } from 'tsup';

export default defineConfig({
  entry: ['src/index.ts', 'src/check-package.ts'],
  format: ['cjs'],
  target: 'node18',
  platform: 'node',
  clean: true,
  // The dev script uses --onSuccess to start Node. Copy the worker before that
  // command, including in watch mode and builds with an alternate output path.
  plugins: [
    {
      name: 'python-worker',
      async buildEnd() {
        await copyFile('src/python_worker.py', join(this.options.outDir, 'python_worker.py'));
      },
    },
  ],
  // A standalone file: the service runs without the workspace packages
  noExternal: ['@mdhaps/plugin-api'],
});
