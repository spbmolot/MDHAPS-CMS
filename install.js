#!/usr/bin/env node
/* eslint-disable @typescript-eslint/no-var-requires */

const { spawnSync } = require('node:child_process');
const path = require('node:path');

const root = __dirname.replace(/^[a-z]:/, (drive) => drive.toUpperCase());
const options = process.argv.slice(2);
for (let i = 0; i < options.length; i++) {
  const option = options[i];
  if (['--help', '-h', '--check', '--yes'].includes(option)) continue;
  if (option === '--theme' && ['default', 'studio'].includes(options[i + 1])) {
    i++;
    continue;
  }
  if (/^--theme=(default|studio)$/.test(option)) continue;
  console.error('Use node install.js [--check | --yes] [--theme default|studio]');
  process.exit(1);
}
const candidates = process.env.MDHAPS_PYTHON
  ? [[process.env.MDHAPS_PYTHON]]
  : process.platform === 'win32'
    ? [['py', '-3.12'], ['python']]
    : [['python3.12'], ['python3'], ['python']];

const selected = candidates.find(([executable, ...args]) => {
  const probe = spawnSync(
    executable,
    [...args, '-I', '-B', '-c', 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'],
    { stdio: 'ignore', windowsHide: true }
  );
  return probe.status === 0;
});

if (!selected) {
  console.error('Install Python 3.12 or set MDHAPS_PYTHON to its executable.');
  process.exitCode = 1;
} else {
  const [executable, ...args] = selected;
  const child = spawnSync(
    executable,
    [...args, '-I', '-B', path.join(root, 'deploy/installers/local.py'), ...options],
    { cwd: root, stdio: 'inherit', windowsHide: true }
  );
  if (child.error) console.error(child.error.message);
  process.exitCode = child.status ?? 1;
}
