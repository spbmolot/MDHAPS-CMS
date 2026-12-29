/** Keep this restricted grammar in sync with the FastAPI extension_contract service. */
import { version as cms } from '../../../package.json';
import { version as pluginApi } from '../../../packages/plugin-api/package.json';

import { ApprovalError } from './approvals';

const supported = new Set([
  'hooks',
  'routes',
  'adminActions',
  'contentTypes',
  'fields',
  'python',
  'settings',
]);
const part = '(0|[1-9][0-9]{0,8})';
const stable = new RegExp('^' + [part, part, part].join('\\.') + '$');

function version(value: string) {
  return stable.exec(value)?.slice(1).map(Number);
}

// Map only the CMS and HTTP API previews implementing this release's
// contract. Keep the SDK, Plugin API and manifest comparators stable-only.
export function contractVersion(component: string, actual: string): string {
  if (
    (component === 'cms' || component === 'api') &&
    /^2\.0\.0-(?:beta|rc)\.[1-9][0-9]{0,8}$/.test(actual)
  )
    return '2.0.0';
  return actual;
}

export function satisfies(actual: string, requirement: unknown): boolean {
  const current = version(actual);
  if (
    !current ||
    typeof requirement !== 'string' ||
    !requirement.trim() ||
    requirement.length > 256 ||
    /[^\t-\r -~]/.test(requirement)
  )
    return false;
  return requirement
    .trim()
    .split(/\s+/)
    .every((term) => {
      const op = /^(>=|<=|>|<|=|\^|~)/.exec(term)?.[0] ?? '';
      const target = version(term.slice(op.length));
      if (!target) return false;

      const diff = current[0] - target[0] || current[1] - target[1] || current[2] - target[2];
      switch (op) {
        case '>=':
          return diff >= 0;
        case '<=':
          return diff <= 0;
        case '>':
          return diff > 0;
        case '<':
          return diff < 0;
        case '^':
        case '~': {
          const pinned = op === '~' ? 2 : target[0] ? 1 : target[1] ? 2 : 3;
          return diff >= 0 && target.slice(0, pinned).every((value, i) => current[i] === value);
        }
        default:
          return diff === 0;
      }
    });
}

export class CompatibilityError extends ApprovalError {}

/** No manifest data in errors: production preflight reports them to the operator. */
export function assertCompatible(manifest: Record<string, unknown>): void {
  const { requires = {}, mdhapsVersion } = manifest;
  if (!requires || typeof requires !== 'object' || Array.isArray(requires)) {
    throw new CompatibilityError('Expected an object in requires');
  }
  if (mdhapsVersion !== undefined && !satisfies(contractVersion('cms', cms), mdhapsVersion)) {
    throw new CompatibilityError('Incompatible mdhapsVersion');
  }
  for (const [key, value] of Object.entries(requires)) {
    if (key === 'capabilities') {
      if (!Array.isArray(value) || value.some((item) => !supported.has(item))) {
        throw new CompatibilityError('Unsupported plugin capability in requires.capabilities');
      }
      continue;
    }
    let actual: string;
    switch (key) {
      case 'cms':
      case 'mdhaps':
        actual = contractVersion('cms', cms);
        break;
      case 'api':
        actual = contractVersion('api', process.env.API_VERSION ?? cms);
        break;
      case 'pluginApi':
        actual = pluginApi;
        break;
      default:
        throw new CompatibilityError('Unknown plugin requirement');
    }
    if (!satisfies(actual, value)) throw new CompatibilityError('Incompatible requires.' + key);
  }
}
