/**
 * Plugin admin actions (buttons plugins add to editors).
 *
 * The list comes from GET /api/plugins/capabilities, already filtered by the
 * caller's permissions. Only requests from the same account and permission
 * set share a promise. Clicking a button POSTs the current form payload to
 * /api/ext/<plugin><route>; the plugin answers either with its result or with
 * a fail-open error envelope { error: { code, message } } (status 200), so an
 * LLM/plugin failure must never break the form.
 */
import { apiFetch } from '@/lib/api';
import type { PluginUi } from '@/lib/pluginUi';

export interface PluginAction {
  plugin: string;
  plugin_label: string;
  id: string;
  label: string;
  /** Captions by interface language; absent in plugins without translations */
  labels?: Record<string, string>;
  placement: 'translation-editor' | 'content-editor' | 'media-library';
  route: string;
  auth: string;
  /** Window the plugin describes itself; absent for a plain button */
  ui?: PluginUi;
}

/** Caption in the interface language, or the plugin's own `label` */
export function actionLabel(action: Pick<PluginAction, 'label' | 'labels'>, locale: string) {
  const labels = action.labels;
  const own = labels && Object.prototype.hasOwnProperty.call(labels, locale) ? labels[locale] : '';
  return typeof own === 'string' && own ? own : action.label;
}

let cache: Promise<PluginAction[]> | null = null;
let audience = '';

export function invalidatePluginActions() {
  cache = null;
  audience = '';
}

export function fetchPluginActions(key: string): Promise<PluginAction[]> {
  if (!cache || key !== audience) {
    audience = key;
    cache = (async () => {
      try {
        const response = await apiFetch('/api/plugins/capabilities');
        if (!response.ok) return [];
        const data = await response.json().catch(() => null);
        return Array.isArray(data?.actions) ? (data.actions as PluginAction[]) : [];
      } catch {
        return [];
      }
    })();
  }
  return cache;
}

export type PluginActionResult =
  | { ok: true; data: Record<string, unknown> }
  | { ok: false; message: string | null };

export async function callPluginAction(
  action: PluginAction,
  payload: unknown
): Promise<PluginActionResult> {
  try {
    const response = await apiFetch(`/api/ext/${action.plugin}${action.route}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload ?? {}),
    });
    const body = await response.json().catch(() => null);
    // The structured plugin error comes first: it is also sent with status 200
    if (body && typeof body === 'object' && body.error && typeof body.error.message === 'string') {
      return { ok: false, message: body.error.message };
    }
    if (!response.ok) {
      return { ok: false, message: typeof body?.detail === 'string' ? body.detail : null };
    }
    if (!body || typeof body !== 'object') return { ok: false, message: null };
    return { ok: true, data: body as Record<string, unknown> };
  } catch {
    return { ok: false, message: null };
  }
}
