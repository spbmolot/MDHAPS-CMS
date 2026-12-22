'use client';

import { useEffect, useRef, useState } from 'react';
import { Check, CircleCheckBig, Copy, KeyRound, Pencil, Plus, X } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { permissionLabel } from '@/lib/access';
import { useI18n } from '@/lib/i18n';
import type { I18nKey } from '@/lib/i18n';
import {
  alertError,
  alertWarning,
  badgeMuted,
  badgePrimary,
  badgeSuccess,
  badgeWarning,
  btnPrimary,
  btnSecondary,
  btnSmDanger,
  btnSmSecondary,
  cardClass,
  checkboxClass,
  inputClass,
  labelClass,
  overlayClass,
  pageDescriptionClass,
  pageTitleClass,
  spinnerClass,
} from '@/components/ui';

interface ApiKey {
  id: string;
  name: string;
  prefix: string;
  scopes: string[];
  created_by: string;
  created_at: string;
  expires_at: string | null;
  last_used_at: string | null;
  revoked_at: string | null;
}

interface CreatedApiKey extends ApiKey {
  key: string;
}

type KeyStatus = 'active' | 'revoked' | 'expired';

const SCOPES = [
  'read:content',
  'write:content',
  'read:media',
  'write:media',
  'read:search',
  '*',
] as const;

type ApiScope = (typeof SCOPES)[number];

const scopeLabelKeys: Record<ApiScope, I18nKey> = {
  'read:content': 'apiKeys.scopeReadContentLabel',
  'write:content': 'apiKeys.scopeWriteContentLabel',
  'read:media': 'apiKeys.scopeReadMediaLabel',
  'write:media': 'apiKeys.scopeWriteMediaLabel',
  'read:search': 'apiKeys.scopeReadSearchLabel',
  '*': 'apiKeys.scopeAllLabel',
};

const scopeDescriptionKeys: Record<ApiScope, I18nKey> = {
  'read:content': 'apiKeys.scopeReadContentDescription',
  'write:content': 'apiKeys.scopeWriteContentDescription',
  'read:media': 'apiKeys.scopeReadMediaDescription',
  'write:media': 'apiKeys.scopeWriteMediaDescription',
  'read:search': 'apiKeys.scopeReadSearchDescription',
  '*': 'apiKeys.scopeAllDescription',
};

const statusKeys: Record<KeyStatus, I18nKey> = {
  active: 'apiKeys.active',
  revoked: 'apiKeys.revoked',
  expired: 'apiKeys.expired',
};

function isApiScope(scope: string): scope is ApiScope {
  return (SCOPES as readonly string[]).includes(scope);
}

function getStatus(apiKey: ApiKey): KeyStatus {
  if (apiKey.revoked_at) return 'revoked';
  if (apiKey.expires_at && new Date(apiKey.expires_at).getTime() <= Date.now()) return 'expired';
  return 'active';
}

function formatDate(value: string | null, locale: string): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(locale);
}

function toDateTimeLocal(value: string | null): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  const pad = (part: number) => String(part).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

async function apiErrorMessage(response: Response, fallback: string): Promise<string> {
  const data: unknown = await response.json().catch(() => null);
  if (!data || typeof data !== 'object' || !('detail' in data)) return fallback;

  const detail = (data as { detail: unknown }).detail;
  if (Array.isArray(detail)) {
    const formatted = detail
      .map((item) => {
        if (item && typeof item === 'object') {
          const issue = item as { loc?: unknown; msg?: unknown };
          const field = Array.isArray(issue.loc) ? String(issue.loc.at(-1)) : undefined;
          const message = typeof issue.msg === 'string' ? issue.msg : String(issue.msg ?? '');
          return field ? `${field}: ${message}` : message;
        }
        return String(item);
      })
      .filter(Boolean)
      .join('; ');
    return formatted || fallback;
  }
  return typeof detail === 'string' ? detail : fallback;
}

interface KeyFormModalProps {
  grantable: string[];
  mode: 'create' | 'edit';
  apiKey?: ApiKey;
  onClose: () => void;
  onCreated: (apiKey: CreatedApiKey) => void;
  onSaved: (apiKey: ApiKey) => void;
}

function KeyFormModal({ mode, apiKey, onClose, onCreated, onSaved, grantable }: KeyFormModalProps) {
  const { t } = useI18n();
  const [name, setName] = useState(apiKey?.name ?? '');
  const [scopes, setScopes] = useState<string[]>(apiKey?.scopes ?? []);
  const [initialExpiresAt] = useState(() => toDateTimeLocal(apiKey?.expires_at ?? null));
  const [expiresAt, setExpiresAt] = useState(initialExpiresAt);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const nameInputRef = useRef<HTMLInputElement>(null);
  const isCreate = mode === 'create';

  useEffect(() => {
    nameInputRef.current?.focus();
  }, []);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !saving) onClose();
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [onClose, saving]);

  // Preserve the full meaning of an existing legacy key until the user
  // explicitly removes its scope. New keys use the same names as roles.
  const options = grantable.filter(
    (scope) => !isApiScope(scope) || scope === '*' || apiKey?.scopes.includes(scope)
  );
  const toggleScope = (scope: string) => {
    setScopes((current) =>
      current.includes(scope) ? current.filter((item) => item !== scope) : [...current, scope]
    );
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmedName = name.trim();
    if (!trimmedName) {
      setError(t('apiKeys.nameRequired'));
      return;
    }
    if (scopes.length === 0) {
      setError(t('apiKeys.scopesRequired'));
      return;
    }

    let expiresAtIso: string | null = null;
    if (expiresAt) {
      const parsed = new Date(expiresAt);
      if (Number.isNaN(parsed.getTime())) {
        setError(t('apiKeys.invalidExpiration'));
        return;
      }
      expiresAtIso = parsed.toISOString();
    }

    if (!isCreate && !apiKey) return;
    setSaving(true);
    setError(null);

    try {
      const endpoint = isCreate ? '/api/api-keys' : `/api/api-keys/${apiKey?.id}`;
      const payload: Record<string, unknown> = {
        name: trimmedName,
        scopes,
      };
      if (isCreate || expiresAt !== initialExpiresAt) {
        payload.expires_at = expiresAtIso;
      }
      const response = await apiFetch(endpoint, {
        method: isCreate ? 'POST' : 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        throw new Error(
          await apiErrorMessage(
            response,
            isCreate ? t('apiKeys.createError') : t('apiKeys.saveError')
          )
        );
      }

      const data = await response.json();
      if (isCreate) {
        onCreated(data as CreatedApiKey);
      } else {
        onSaved(data as ApiKey);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : isCreate
            ? t('apiKeys.createError')
            : t('apiKeys.saveError')
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className={overlayClass}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="api-key-form-title"
        className={`${cardClass} shadow-pop p-6 w-full max-w-2xl max-h-[90vh] overflow-y-auto`}
      >
        <div className="flex items-start justify-between gap-4 mb-5">
          <div>
            <h2 id="api-key-form-title" className="text-xl font-bold text-foreground">
              {isCreate ? t('apiKeys.createTitle') : t('apiKeys.editTitle')}
            </h2>
            <p className="text-sm text-muted mt-1">{t('apiKeys.formSubtitle')}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            aria-label={t('common.close')}
            className="p-2 rounded-lg text-muted hover:text-foreground hover:bg-foreground/5 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {error && <div className={`mb-5 ${alertError}`}>{error}</div>}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label htmlFor="api-key-name" className={labelClass}>
              {t('apiKeys.name')}
            </label>
            <input
              ref={nameInputRef}
              id="api-key-name"
              type="text"
              value={name}
              onChange={(event) => setName(event.target.value)}
              className={inputClass}
              placeholder={t('apiKeys.namePlaceholder')}
              maxLength={120}
            />
          </div>

          <fieldset>
            <legend className={labelClass}>{t('apiKeys.scopes')}</legend>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {options.map((scope) => (
                <label
                  key={scope}
                  className={`flex items-start gap-3 p-3 rounded-lg cursor-pointer transition-colors ${
                    scopes.includes(scope)
                      ? 'bg-primary/10 border border-primary/40'
                      : 'bg-surface-muted/50 border border-border/60 hover:border-border-strong'
                  }`}
                >
                  <input
                    type="checkbox"
                    value={scope}
                    checked={scopes.includes(scope)}
                    onChange={() => toggleScope(scope)}
                    className={`${checkboxClass} mt-1`}
                  />
                  <span>
                    <span className="block text-sm font-medium text-foreground">
                      {isApiScope(scope) ? t(scopeLabelKeys[scope]) : permissionLabel(scope, t)}
                    </span>
                    <span className="block text-xs text-muted mt-0.5">
                      <code dir="ltr">{scope}</code>
                      {isApiScope(scope) && ' · ' + t(scopeDescriptionKeys[scope])}
                    </span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>

          <div>
            <label htmlFor="api-key-expires-at" className={labelClass}>
              {t('apiKeys.expirationOptional')}
            </label>
            <input
              id="api-key-expires-at"
              type="datetime-local"
              value={expiresAt}
              onChange={(event) => setExpiresAt(event.target.value)}
              className={inputClass}
            />
            <p className="mt-1.5 text-sm text-muted">{t('apiKeys.expirationHelp')}</p>
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button type="button" onClick={onClose} disabled={saving} className={btnSecondary}>
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={saving || !name.trim() || scopes.length === 0}
              className={btnPrimary}
            >
              {saving
                ? isCreate
                  ? t('common.creating')
                  : t('common.saving')
                : isCreate
                  ? t('apiKeys.createKey')
                  : t('common.saveChanges')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function copyWithFallback(text: string): boolean {
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.setAttribute('readonly', '');
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  document.body.appendChild(textarea);
  textarea.select();
  const copied = document.execCommand('copy');
  document.body.removeChild(textarea);
  return copied;
}

function CreatedKeyModal({ apiKey, onClose }: { apiKey: CreatedApiKey; onClose: () => void }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);
  const copyButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    copyButtonRef.current?.focus();
  }, []);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  const handleCopy = async () => {
    let success = false;
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(apiKey.key);
        success = true;
      } catch {
        success = copyWithFallback(apiKey.key);
      }
    } else {
      success = copyWithFallback(apiKey.key);
    }

    if (success) {
      setCopyError(null);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } else {
      setCopyError(t('apiKeys.copyFailed'));
    }
  };

  return (
    <div className={overlayClass}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="created-api-key-title"
        className={`${cardClass} shadow-pop p-6 w-full max-w-2xl`}
      >
        <div className="flex items-start gap-3 mb-5">
          <CircleCheckBig className="w-7 h-7 text-success shrink-0" />
          <div>
            <h2 id="created-api-key-title" className="text-xl font-bold text-foreground">
              {t('apiKeys.keyCreated')}
            </h2>
            <p className="text-sm text-muted mt-1">{apiKey.name}</p>
          </div>
        </div>

        <div className={`${alertWarning} mb-4`}>{t('apiKeys.oneTimeKeyWarning')}</div>

        <div>
          <span id="created-api-key-label" className={labelClass}>
            {t('apiKeys.keyLabel')}
          </span>
          <div className="flex flex-col sm:flex-row gap-3">
            <code
              aria-labelledby="created-api-key-label"
              className="flex-1 p-4 bg-background border border-border rounded-lg text-success font-mono text-sm break-all"
            >
              {apiKey.key}
            </code>
            <button type="button" ref={copyButtonRef} onClick={handleCopy} className={btnSecondary}>
              {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
              {copied ? t('apiKeys.copied') : t('apiKeys.copyKey')}
            </button>
          </div>
        </div>

        {copyError && <div className={`mt-4 ${alertError}`}>{copyError}</div>}

        <div className="flex justify-end mt-6">
          <button type="button" onClick={onClose} className={btnPrimary}>
            {t('apiKeys.done')}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function ApiKeysPage() {
  const { t, locale } = useI18n();
  const [keys, setKeys] = useState<ApiKey[]>([]);
  const [grantable, setGrantable] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null);
  const [editingKey, setEditingKey] = useState<ApiKey | null>(null);
  const [createdKey, setCreatedKey] = useState<CreatedApiKey | null>(null);

  const fetchKeys = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await apiFetch('/api/api-keys');
      if (!response.ok) {
        throw new Error(await apiErrorMessage(response, t('apiKeys.loadError')));
      }
      const data = await response.json();
      setKeys(Array.isArray(data.items) ? data.items : []);
      setGrantable(data.grantable_scopes ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('apiKeys.loadError'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchKeys();
  }, []);

  const openCreateModal = () => {
    setEditingKey(null);
    setModalMode('create');
  };

  const openEditModal = (apiKey: ApiKey) => {
    setEditingKey(apiKey);
    setModalMode('edit');
  };

  const closeModal = () => {
    setModalMode(null);
    setEditingKey(null);
  };

  const handleCreated = (apiKey: CreatedApiKey) => {
    const withoutSecret: ApiKey = {
      id: apiKey.id,
      name: apiKey.name,
      prefix: apiKey.prefix,
      scopes: apiKey.scopes,
      created_by: apiKey.created_by,
      created_at: apiKey.created_at,
      expires_at: apiKey.expires_at,
      last_used_at: apiKey.last_used_at,
      revoked_at: apiKey.revoked_at,
    };
    setKeys((current) => [withoutSecret, ...current]);
    setCreatedKey(apiKey);
    closeModal();
  };

  const handleSaved = (apiKey: ApiKey) => {
    setKeys((current) => current.map((item) => (item.id === apiKey.id ? apiKey : item)));
    closeModal();
  };

  const handleRevoke = async (apiKey: ApiKey) => {
    if (!confirm(t('apiKeys.revokeConfirm', { name: apiKey.name }))) return;

    setError(null);
    try {
      const response = await apiFetch(`/api/api-keys/${apiKey.id}`, {
        method: 'DELETE',
      });
      if (!response.ok) {
        throw new Error(await apiErrorMessage(response, t('apiKeys.revokeFailed')));
      }
      await fetchKeys();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('apiKeys.revokeFailed'));
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-8 gap-4 flex-wrap">
        <div>
          <h1 className={pageTitleClass}>{t('apiKeys.title')}</h1>
          <p className={pageDescriptionClass}>{t('apiKeys.subtitle')}</p>
        </div>
        {grantable.length > 0 && (
          <button onClick={openCreateModal} className={btnPrimary}>
            <Plus className="w-4 h-4" />
            {t('apiKeys.createKey')}
          </button>
        )}
      </div>

      {error && <div className={`mb-6 ${alertError}`}>{error}</div>}

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className={spinnerClass}></div>
        </div>
      ) : keys.length === 0 && !error ? (
        <div className="text-center py-12">
          <KeyRound className="w-12 h-12 text-muted/40 mx-auto mb-4" />
          <p className="text-muted mb-4">{t('apiKeys.noKeys')}</p>
          {grantable.length > 0 && (
            <button onClick={openCreateModal} className="text-primary hover:underline">
              {t('apiKeys.noKeysCta')}
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          {keys.map((apiKey) => {
            const status = getStatus(apiKey);
            const statusBadge =
              status === 'active' ? badgeSuccess : status === 'expired' ? badgeWarning : badgeMuted;
            const canManage =
              status !== 'revoked' && apiKey.scopes.every((scope) => grantable.includes(scope));

            return (
              <div key={apiKey.id} data-testid={`key-${apiKey.id}`} className={`${cardClass} p-6`}>
                <div className="flex items-start justify-between gap-4 flex-wrap">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-3 mb-2 flex-wrap">
                      <h2 className="text-lg font-semibold text-foreground break-all">
                        {apiKey.name}
                      </h2>
                      <span className={statusBadge}>{t(statusKeys[status])}</span>
                    </div>

                    <code className="inline-block text-foreground font-mono text-sm bg-foreground/5 px-2 py-1 rounded-md break-all mb-3">
                      mk_live_{apiKey.prefix}…
                    </code>

                    <div className="flex flex-wrap gap-2 mb-4">
                      {apiKey.scopes.map((scope) => (
                        <span key={scope} className={badgePrimary} title={scope}>
                          {isApiScope(scope) ? t(scopeLabelKeys[scope]) : permissionLabel(scope, t)}
                        </span>
                      ))}
                    </div>

                    <dl className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
                      <div>
                        <dt className="text-xs font-medium uppercase tracking-wide text-muted/80">
                          {t('apiKeys.createdAt')}
                        </dt>
                        <dd className="text-foreground mt-1">
                          {formatDate(apiKey.created_at, locale)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs font-medium uppercase tracking-wide text-muted/80">
                          {t('apiKeys.expiresAt')}
                        </dt>
                        <dd className="text-foreground mt-1">
                          {formatDate(apiKey.expires_at, locale)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs font-medium uppercase tracking-wide text-muted/80">
                          {t('apiKeys.lastUsedAt')}
                        </dt>
                        <dd className="text-foreground mt-1">
                          {formatDate(apiKey.last_used_at, locale)}
                        </dd>
                      </div>
                    </dl>
                  </div>

                  {canManage && (
                    <div className="flex items-center gap-2 shrink-0">
                      <button onClick={() => openEditModal(apiKey)} className={btnSmSecondary}>
                        <Pencil className="w-4 h-4" />
                        {t('apiKeys.edit')}
                      </button>
                      <button onClick={() => handleRevoke(apiKey)} className={btnSmDanger}>
                        {t('apiKeys.revoke')}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {modalMode && (
        <KeyFormModal
          mode={modalMode}
          grantable={grantable}
          apiKey={editingKey ?? undefined}
          onClose={closeModal}
          onCreated={handleCreated}
          onSaved={handleSaved}
        />
      )}

      {createdKey && <CreatedKeyModal apiKey={createdKey} onClose={() => setCreatedKey(null)} />}
    </div>
  );
}
