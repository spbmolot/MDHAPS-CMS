// Run after the workspace build. Use a standalone install so root overrides
// cannot hide broken versions or missing packages in a user's new theme.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const cli = resolve('packages/create-cms-theme/dist/index.js');
const versions = JSON.parse(readFileSync('package.json', 'utf8')).pnpm.overrides;
const work = mkdtempSync(join(tmpdir(), 'mdhaps-generator-'));
try {
  for (const [name, ...flags] of [['theme-ts'], ['theme-js', '--javascript', '--no-tailwind']]) {
    execFileSync(process.execPath, [cli, '--defaults', name, ...flags], {cwd: work, stdio:'inherit'});
    const cwd = join(work, name);
    const manifest = JSON.parse(readFileSync(join(cwd,'package.json'),'utf8'));
    assert.deepEqual(manifest.dependencies, versions);
    const install = ['install','--ignore-workspace','--no-frozen-lockfile'];
    const opts = { cwd, stdio:'inherit' };
    if(process.platform === 'win32') {
      execFileSync('cmd.exe', ['/d','/c','pnpm', ...install],opts);
    } else {
      execFileSync('pnpm', install, opts);
    }
    execFileSync(process.execPath, ['node_modules/next/dist/bin/next','build','--webpack'], opts);
    assert.ok(readFileSync(join(cwd,'.next','server','app','index.html'),'utf8').includes('A new MDHAPS theme'));
  }
} finally {
  rmSync(work, {recursive:true,force:true,maxRetries:3});
}
