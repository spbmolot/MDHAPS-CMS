'use client';

import { useEffect, useState } from 'react';
import { Sparkles } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { useAccess } from '@/lib/access';
import { btnSmSecondary } from '@/components/ui';
import {
  actionLabel,
  callPluginAction,
  fetchPluginActions,
  type PluginAction,
} from '@/lib/pluginActions';

export const isUtmBuilder = (action: PluginAction) =>
  action.plugin === 'utm-builder' && action.id === 'build' && action.placement === 'content-editor';

export const isTranslationCheck = (action: PluginAction) =>
  action.plugin === 'translation-check' &&
  action.id === 'check' &&
  action.placement === 'translation-editor';

export const isMarkdownExport = (action: PluginAction) =>
  action.plugin === 'markdown-export' &&
  action.id === 'download' &&
  action.placement === 'content-editor';

export const isBrandCheck = (action: PluginAction) =>
  action.plugin === 'brand-dictionary' &&
  action.id === 'check' &&
  action.placement === 'content-editor';

export const isPhotoRedaction = (action: PluginAction) =>
  action.plugin === 'photo-redaction' &&
  action.id === 'redact' &&
  action.placement === 'media-library';

export const isPhotoStudio = (action: PluginAction) =>
  action.plugin === 'photo-studio' &&
  action.id === 'copies' &&
  action.placement === 'media-library';

export const isImagePalette = (action: PluginAction) =>
  action.plugin === 'image-palette' &&
  action.id === 'palette' &&
  action.placement === 'media-library';

export const isWatermark = (action: PluginAction) =>
  action.plugin === 'watermark' && action.id === 'stamp' && action.placement === 'media-library';

export const isTypographer = (action: PluginAction) =>
  action.plugin === 'typographer' &&
  action.id === 'preview' &&
  action.placement === 'content-editor';

export const isRewrite = (action: PluginAction) =>
  action.plugin === 'ai-assistant' &&
  action.id === 'rewrite' &&
  action.placement === 'content-editor';

export function usePluginActions(placement: PluginAction['placement']) {
  const { account, can } = useAccess();
  const audience = can('plugins:use') ? [account.id, ...account.permissions].join('|') : '';
  const [snapshot, setSnapshot] = useState<{
    audience: string;
    placement: PluginAction['placement'];
    actions: PluginAction[];
  } | null>(null);
  useEffect(() => {
    if (!audience) return;
    let cancelled = false;
    fetchPluginActions(audience).then((all) => {
      if (!cancelled)
        setSnapshot({ audience, placement, actions: all.filter((a) => a.placement === placement) });
    });
    return () => {
      cancelled = true;
    };
  }, [placement, audience]);
  return snapshot?.audience === audience && snapshot.placement === placement
    ? snapshot.actions
    : [];
}

interface PluginActionButtonsProps {
  placement: PluginAction['placement'];
  /** Builds the POST payload at click time, so it always uses current form state */
  buildPayload: (action: PluginAction) => unknown;
  /** Receives the successful response body; merging into the form is the caller's job */
  onResult: (data: Record<string, unknown>, action: PluginAction) => void;
  className?: string;
}

/**
 * Buttons plugins declared for this placement (GET /api/plugins/capabilities).
 * Renders nothing when no plugin provides an action here. Errors are shown
 * inline as text — the form itself is never affected (fail-open).
 */
export default function PluginActionButtons({
  placement,
  buildPayload,
  onResult,
  className,
}: PluginActionButtonsProps) {
  const { t, locale } = useI18n();
  const actions = usePluginActions(placement).filter(
    (action) =>
      !isUtmBuilder(action) &&
      !isTranslationCheck(action) &&
      !isRewrite(action) &&
      !isTypographer(action) &&
      !isPhotoStudio(action) &&
      !isWatermark(action) &&
      !isPhotoRedaction(action) &&
      !isImagePalette(action) &&
      !isMarkdownExport(action) &&
      !isBrandCheck(action)
  );
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (actions.length === 0) return null;

  const run = async (action: PluginAction) => {
    setBusyId(action.id);
    setError(null);
    try {
      const result = await callPluginAction(action, buildPayload(action));
      if (result.ok) onResult(result.data, action);
      else setError(result.message ?? t('pluginActions.failed'));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <span className={className}>
      <span className="inline-flex flex-wrap items-center gap-2">
        {actions.map((action) => (
          <button
            key={`${action.plugin}:${action.id}`}
            type="button"
            onClick={() => run(action)}
            disabled={busyId !== null}
            title={action.plugin_label}
            className={btnSmSecondary}
          >
            <Sparkles className="w-3.5 h-3.5 text-accent" />
            {busyId === action.id ? t('pluginActions.working') : actionLabel(action, locale)}
          </button>
        ))}
        {error && (
          <span role="alert" className="text-sm text-danger">
            {error}
          </span>
        )}
      </span>
    </span>
  );
}
