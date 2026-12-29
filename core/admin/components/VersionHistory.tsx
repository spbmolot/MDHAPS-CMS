'use client';

import { useEffect, useState } from 'react';
import { ChevronDown, PenLine, RotateCcw, Rocket, Sparkles } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useAccess } from '@/lib/access';
import { parseApiErrorResponse } from '@/lib/apiError';
import { useI18n } from '@/lib/i18n';
import { blockLabels } from './translation-center/BlockLabels';
import type { I18nKey } from '@/lib/i18n';
import { btnSmSecondary, cardClass } from '@/components/ui';

interface Version {
  id: string;
  version: number;
  slug: string;
  status: string;
  change_type: string;
  change_summary: string | null;
  created_by: string;
  created_at: string;
}

interface VersionHistoryProps {
  contentType: string;
  slug: string;
  currentVersion: number;
  readOnly?: boolean;
  onRestore?: () => void;
  onVersionConflict: () => void;
}

interface Difference {
  change?: 'position';
  path: (string | number)[];
  kind: 'add' | 'remove' | 'replace';
  old?: unknown;
  new?: unknown;
}

function Comparison({
  path,
  version,
  current,
}: {
  path: string;
  version: number;
  current: number;
}) {
  const { t, locale } = useI18n();
  const [open, setOpen] = useState(false);
  const [changes, setChanges] = useState<Difference[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setChanges(null);
    setFailed(false);
    async function compare() {
      try {
        const res = await apiFetch(path + '?version_a=' + version + '&version_b=' + current);
        if (!res.ok) throw new Error();
        const data = await res.json();
        if (!Array.isArray(data.differences)) throw new Error();
        if (!cancelled) setChanges(data.differences);
      } catch {
        if (!cancelled) setFailed(true);
      }
    }
    void compare();
    return () => {
      cancelled = true;
    };
  }, [open, path, version, current]);

  const display = (value: unknown) =>
    typeof value === 'string'
      ? value
      : JSON.stringify(value, (key, item) => (key === '_block_id' ? undefined : item), 2);
  return (
    <div className="w-full min-w-0">
      <button
        type="button"
        aria-expanded={open}
        className={btnSmSecondary}
        onClick={() => setOpen(!open)}
      >
        {t('comparison.compare')}
      </button>
      {open && (
        <div className="mt-3 space-y-3 text-sm" aria-live="polite">
          {failed ? (
            <p role="alert">{t('comparison.error')}</p>
          ) : changes === null ? (
            t('versionHistory.loading')
          ) : !changes.length ? (
            t('comparison.equal')
          ) : (
            <div className="max-h-96 overflow-auto divide-y divide-border">
              {changes.map((change) => (
                <div
                  key={JSON.stringify([change.kind, change.path, change.change])}
                  className="space-y-1 py-2 break-words"
                >
                  {change.change === 'position' && <p>{blockLabels[locale].moved}</p>}
                  <code className="font-medium">{change.path.join('.')}</code>
                  {change.kind !== 'add' && (
                    <div className="bg-danger/10 p-2 whitespace-pre-wrap">
                      <span className="font-semibold text-danger">− v{version} </span>
                      {display(change.old)}
                    </div>
                  )}
                  {change.kind !== 'remove' && (
                    <div className="bg-success/10 p-2 whitespace-pre-wrap">
                      <span className="font-semibold text-success">+ v{current} </span>
                      {display(change.new)}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

const CHANGE_TYPE_KEYS: Record<string, I18nKey> = {
  create: 'versionHistory.typeCreate',
  publish: 'versionHistory.typePublish',
  unpublish: 'versionHistory.typeUnpublish',
  restore: 'versionHistory.typeRestore',
  update: 'versionHistory.typeUpdate',
};

export default function VersionHistory({
  contentType,
  slug,
  currentVersion,
  readOnly,
  onRestore,
  onVersionConflict,
}: VersionHistoryProps) {
  const { t, locale } = useI18n();
  const { can } = useAccess();
  const [versions, setVersions] = useState<Version[]>([]);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState(false);
  const [restoring, setRestoring] = useState<number | null>(null);

  const fetchVersions = async () => {
    try {
      const res = await apiFetch(
        `/api/content/${encodeURIComponent(contentType)}/${encodeURIComponent(slug)}/versions?limit=10`
      );
      if (res.ok) {
        const data = await res.json();
        setVersions(data.items || []);
      }
    } catch (err) {
      console.error('Failed to fetch versions:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (expanded && versions.length === 0) {
      fetchVersions();
    }
  }, [expanded]);

  const handleRestore = async (versionNum: number) => {
    if (!confirm(t('versionHistory.confirmRestore', { version: versionNum }))) {
      return;
    }

    setRestoring(versionNum);
    try {
      const res = await apiFetch(
        `/api/content/${encodeURIComponent(contentType)}/${encodeURIComponent(slug)}/versions/${versionNum}/restore?expected_version=${currentVersion}`,
        {
          method: 'POST',
        }
      );
      if (res.ok) {
        alert(t('versionHistory.restored'));
        onRestore?.();
      } else {
        const error = await parseApiErrorResponse(res, t('versionHistory.restoreFailed'));
        if (res.status === 409 && error.code === 'version_conflict') {
          onVersionConflict();
        } else {
          alert(error.message);
        }
      }
    } catch (err) {
      alert(t('versionHistory.restoreError'));
    } finally {
      setRestoring(null);
    }
  };

  const getChangeTypeColor = (type: string) => {
    switch (type) {
      case 'create':
        return 'text-success';
      case 'publish':
        return 'text-primary';
      case 'unpublish':
        return 'text-warning';
      case 'restore':
        return 'text-accent';
      default:
        return 'text-muted';
    }
  };

  const ChangeTypeIcon = ({ type }: { type: string }) => {
    const className = `w-4 h-4 ${getChangeTypeColor(type)}`;
    switch (type) {
      case 'create':
        return <Sparkles className={className} />;
      case 'publish':
        return <Rocket className={className} />;
      case 'unpublish':
        return <PenLine className={className} />;
      case 'restore':
        return <RotateCcw className={className} />;
      default:
        return <PenLine className={className} />;
    }
  };

  return (
    <div className={cardClass}>
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() => setExpanded(!expanded)}
        className="flex w-full flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-4 text-start transition-colors hover:bg-surface-muted/60 sm:px-6"
      >
        <div className="flex items-center gap-2">
          <span className="text-foreground font-medium">{t('versionHistory.title')}</span>
          <span className="text-muted/70 text-sm">v{currentVersion}</span>
        </div>
        <ChevronDown
          className={`w-5 h-5 text-muted transition-transform ${expanded ? 'rotate-180' : ''}`}
        />
      </button>

      {expanded && (
        <div className="border-t border-border p-4">
          {loading ? (
            <div className="text-center py-4 text-muted">{t('versionHistory.loading')}</div>
          ) : versions.length === 0 ? (
            <div className="text-center py-4 text-muted">{t('versionHistory.empty')}</div>
          ) : (
            <div className="space-y-2">
              {versions.map((version) => (
                <div
                  key={version.id}
                  className={`flex flex-wrap gap-3 items-center justify-between p-3 rounded-lg ${
                    version.version === currentVersion
                      ? 'bg-primary/10 border border-primary/30'
                      : 'bg-surface-muted/50 border border-border/60'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <span className="w-8 h-8 rounded-full bg-foreground/5 flex items-center justify-center shrink-0">
                      <ChangeTypeIcon type={version.change_type} />
                    </span>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-foreground font-medium">v{version.version}</span>
                        <span
                          className={`text-xs font-medium ${getChangeTypeColor(version.change_type)}`}
                        >
                          {CHANGE_TYPE_KEYS[version.change_type]
                            ? t(CHANGE_TYPE_KEYS[version.change_type])
                            : version.change_type}
                        </span>
                        {version.version === currentVersion && (
                          <span className="text-xs bg-primary text-primary-foreground px-2 py-0.5 rounded-md font-medium">
                            {t('versionHistory.current')}
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-muted/80 mt-0.5">
                        {new Date(version.created_at).toLocaleString(locale)}
                        {version.change_summary && ` — ${version.change_summary}`}
                      </div>
                    </div>
                  </div>

                  {!readOnly && can('content:publish') && version.version !== currentVersion && (
                    <button
                      type="button"
                      onClick={() => handleRestore(version.version)}
                      disabled={restoring !== null}
                      className={btnSmSecondary}
                    >
                      {restoring === version.version
                        ? t('versionHistory.restoring')
                        : t('versionHistory.restore')}
                    </button>
                  )}
                  {version.version !== currentVersion && (
                    <Comparison
                      version={version.version}
                      current={currentVersion}
                      path={`/api/content/${encodeURIComponent(contentType)}/${encodeURIComponent(slug)}/versions/compare`}
                    />
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
