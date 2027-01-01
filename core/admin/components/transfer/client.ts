import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';

import { domainLabels } from './domainLabels';
import { labels } from './labels';

export async function request<T>(
  path: string,
  method = 'GET',
  data?: unknown,
  signal?: AbortSignal
): Promise<T> {
  const response = await apiFetch('/api/' + path, {
    method,
    signal,
    ...(data === undefined
      ? {}
      : {
          body: JSON.stringify(data),
          headers: { 'Content-Type': 'application/json' },
        }),
  });
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    const code = typeof detail === 'string' ? detail : detail?.code;
    throw new Error(
      code ||
        (response.status === 403 ? 'forbidden' : response.status === 422 ? 'schema' : 'failed')
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export function useTools() {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const d = domainLabels[locale];
  function errorMessage(error: unknown) {
    const code = error instanceof Error ? error.message : '';
    switch (code) {
      case 'rights_required':
        return d.rights;
      case 'confirmation_required':
        return d.exposure;
      case 'invalid_site':
        return d.invalidSite;
      case 'wp_empty':
        return d.wpEmpty;
      case 'proof_failed':
        return d.proofFailed;
      case 'proof_expired':
      case 'invalid_stage':
      case 'stage_missing':
        return d.expired;
      case 'source_unavailable':
        return d.unavailable;
      case 'transfer_busy':
        return d.busy;
      case 'transfer_limit':
        return d.limited;
      case 'invalid_media':
        return d.invalidMedia;
      case 'forbidden':
        return t('access.denied');
      case 'schema':
        return l.schema;
      case 'duplicate':
        return l.duplicate;
      case 'source_conflict':
        return l.conflict;
      case 'modified':
        return l.modified;
      case 'copy_conflict':
      case 'count_changed':
      case 'empty_selection':
      case 'version_conflict':
      case 'not_found':
        return t('content.versionConflict');
      case 'site_limit':
        return l.limits;
      case 'file_unavailable':
        return l.fileUnavailable;
      case 'invalid_export':
      case 'too_large':
      case 'too_many':
      case 'invalid_selection':
        return l.badFile;
      default:
        return t('access.failed');
    }
  }
  return { l, d, locale, t, errorMessage };
}
