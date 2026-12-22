import { lstatSync, readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';

export const SLUG = /^[a-z0-9][a-z0-9-]{0,63}$/;
// Matches plugin-<slug>-v<version> in package_plugin.py. No ranges or wildcards.
const VERSION = /^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$/;

export class ApprovalError extends Error {}

interface Approved {
  slug: string;
  version: string;
}

export function approvals(root: string, warn: (message: string) => void): Approved[] {
  const directory = lstatSync(root, { throwIfNoEntry: false });
  if (!directory) return [];
  if (!directory.isDirectory()) throw new ApprovalError('PLUGINS_DIR must be a real directory');
  const file = path.join(root, 'approved.json');
  const info = lstatSync(file, { throwIfNoEntry: false });
  if (!info) {
    if (
      readdirSync(root, { withFileTypes: true }).some((d) => d.isDirectory() || d.isSymbolicLink())
    ) {
      warn(
        'Missing PLUGINS_DIR/approved.json. No plugins loaded. Review approved versions in docs/en/plugins.md before restarting.'
      );
    }
    return [];
  }
  if (!info.isFile()) throw new ApprovalError('approved.json must be a regular file');
  let list: unknown;
  try {
    list = JSON.parse(readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
  } catch {
    throw new ApprovalError('Cannot read approved.json as JSON');
  }
  if (!Array.isArray(list)) throw new ApprovalError('approved.json must be a list');
  const names = new Set<string>();
  for (const [i, item] of list.entries()) {
    if (
      typeof item?.slug !== 'string' ||
      !SLUG.test(item.slug) ||
      typeof item.version !== 'string' ||
      !VERSION.test(item.version) ||
      Object.keys(item).length !== 2 ||
      names.has(item.slug)
    ) {
      throw new ApprovalError('Invalid slug/version or duplicate in approved.json at index ' + i);
    }
    names.add(item.slug);
  }
  return list.sort((a, b) => a.slug.localeCompare(b.slug));
}

/** Includes nested dependencies, manifests, symlinks and Windows junctions. */
export function checkTree(dir: string) {
  if (!lstatSync(dir, { throwIfNoEntry: false })?.isDirectory()) {
    throw new ApprovalError('Missing or linked approved plugin directory');
  }
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) checkTree(path.join(dir, entry.name));
    else if (!entry.isFile()) throw new ApprovalError('Plugin contains a link or special file');
  }
}
