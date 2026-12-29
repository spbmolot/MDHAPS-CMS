export type Brand = { name: string; color: string; logo_url: string | null };
export type Membership = { manage: boolean; brand: Brand };
export type SiteTemplate = 'default' | 'studio';
export type Operation =
  | 'provision'
  | 'check'
  | 'backup'
  | 'probe'
  | 'restore_check'
  | 'update_cms'
  | 'update_theme'
  | 'update_plugins'
  | 'domain'
  | 'certificate';
export type Client = { id: string; email: string; username: string };
export type Archive = { name: string; created_at: string; size: number };
export type Recovery = {
  checked_at: string;
  duration_ms: number;
  rpo_seconds: number;
  checks: string[];
  mode: 'isolated' | 'external';
};
export type Rollout = {
  id: string;
  revision: number;
  status: 'running' | 'waiting' | 'restart' | 'failed' | 'reconcile' | 'completed' | 'cancelled';
  created_at: string;
  updated_at: string;
  wave: number;
  sites: {
    id: string;
    state: 'pending' | 'running' | 'updated' | 'restart' | 'failed' | 'reconcile';
    before: string | null;
    after: string | null;
    error: string | null;
  }[];
};
export type Site = {
  database: 'sqlite' | 'postgresql' | 'unknown';
  operations: Operation[];
  probe_status: 'unknown' | 'ready' | 'failed' | 'stale';
  probed_at: string | null;
  recovery: Recovery | null;
  reconciliation_required: boolean;
  reconciliation_revision: number;
  id: string;
  name: string;
  template: SiteTemplate;
  provisioned: boolean;
  domain: string | null;
  status: 'unknown' | 'ready' | 'degraded' | 'offline';
  url: string | null;
  admin_url: string | null;
  cms_version: string | null;
  theme_version: string | null;
  plugins_version: string | null;
  last_backup_at: string | null;
  backups: number;
  certificate_status: 'none' | 'pending' | 'valid' | 'expired' | 'error';
  certificate_expires_at: string | null;
  restart_required: boolean;
  checked_at: string | null;
  busy: Operation | string | null;
  message?: string | null;
  client_ids?: string[];
  history?: { action: string; at: string; ok: boolean; message: string | null }[];
};
export type Fleet = {
  enabled: boolean;
  manage: boolean;
  brand: Brand;
  templates: SiteTemplate[];
  sites: Site[];
  clients?: Client[];
};

export const sitePath = (id: string) => '/api/fleet/sites/' + encodeURIComponent(id);

// A project opens in its own origin. Credentials are never attached to the link.
export function publicLink(value: string | null) {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    if ((url.protocol === 'https:' || url.protocol === 'http:') && !url.username && !url.password)
      return url.href;
  } catch {
    // A missing or malformed address should not become a clickable link.
  }
  return undefined;
}

export function displayTime(time: string | null, locale: string) {
  if (!time || !Number.isFinite(Date.parse(time))) return '—';
  return new Date(time).toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
}

// If capabilities are missing or outdated, request a fresh site check first.
export function canRun(site: Site, action: Operation) {
  if (site.busy || !site.provisioned) return false;
  if (action.startsWith('update_') && site.reconciliation_required) return false;
  return site.operations?.includes(action) || (action === 'check' && !site.operations?.length);
}

export function needsAttention(site: Site) {
  return (
    site.status !== 'ready' ||
    site.reconciliation_required ||
    site.probe_status === 'failed' ||
    site.probe_status === 'stale' ||
    site.restart_required ||
    ['expired', 'pending', 'error'].includes(site.certificate_status) ||
    !!(
      site.certificate_expires_at &&
      Date.parse(site.certificate_expires_at) < Date.now() + 30 * 86400_000
    )
  );
}
