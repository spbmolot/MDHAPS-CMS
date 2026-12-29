import { extensionIncompatible } from '@/lib/extensionCompatibility';
import type { LocaleCode } from '@/lib/i18n';
import { labels } from './labels';
import { rolloutLabels } from './rolloutLabels';

export function operationName(locale: LocaleCode, action: string) {
  const l = labels[locale],
    r = rolloutLabels[locale];
  if (action === 'probe' || action === 'restore_check' || action === 'reconcile') return r[action];
  if (action === 'rollout') return r.group;
  return Object.hasOwn(l, action) ? l[action as keyof typeof l] : action;
}

export function failureMessage(locale: LocaleCode, code: string) {
  const l = labels[locale],
    r = rolloutLabels[locale];
  switch (code) {
    case 'extension_incompatible':
      return extensionIncompatible[locale];
    case 'site_exists':
    case 'domain_in_use':
    case 'site_busy':
      return l[code];
    case 'submissions_changed':
    case 'reconciliation_required':
      return r.reconcileHint;
    case 'restart_required':
      return r.restartHint;
    case 'certificate_failed':
      return l.certificate + ' · ' + l.error;
    case 'domain_failed':
      return l.domain + ' · ' + l.error;
    case 'check_failed':
      return r.health_failed;
    case 'not_installed':
    case 'provision_failed':
      return l.provision + ' · ' + l.error;
    case 'invalid_site':
      return r.site_changed;
    case 'backup_invalid':
    case 'backup_failed':
    case 'recovery_failed':
    case 'postgres_migration_required':
    case 'site_changed':
    case 'rollout_busy':
    case 'stale_revision':
    case 'probe_failed':
    case 'probe_missing':
    case 'health_failed':
    case 'update_failed':
    case 'interrupted':
    case 'release_changed':
      return r[code];
    default:
      return l.failed;
  }
}
