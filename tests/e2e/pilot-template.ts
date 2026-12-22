import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

// Test the exact offline template and its CSP, including the current shared color picker.
export const trialTemplate = execFileSync(
  'python',
  [
    '-X',
    'utf8',
    '-c',
    'from scripts.pilot.appearance import trial_template; print(trial_template())',
  ],
  { cwd: join(__dirname, '../../core/api'), encoding: 'utf8' }
);
