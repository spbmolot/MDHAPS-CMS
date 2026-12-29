'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import { parseApiErrorResponse } from '@/lib/apiError';
import { useI18n } from '@/lib/i18n';
import { labels } from './labels';
import { failureMessage } from './rolloutMessages';
import { canRun, sitePath, type Fleet, type Operation, type Site } from './types';

class FleetError extends Error {
  constructor(
    message: string,
    readonly code?: string
  ) {
    super(message);
  }
}

export async function request<T>(
  path: string,
  fallback: string,
  body?: object,
  method = 'POST',
  signal?: AbortSignal
): Promise<T> {
  const response = await apiFetch(
    path,
    body
      ? {
          method,
          body: JSON.stringify(body),
          headers: { 'Content-Type': 'application/json' },
          signal,
        }
      : { signal }
  );
  if (!response.ok) {
    const error = await parseApiErrorResponse(response, fallback);
    throw new FleetError(error.message, error.code);
  }
  return response.json();
}

type Notice = { error: boolean; text: string };
export function useFleet() {
  const { locale } = useI18n();
  const l = labels[locale];
  const manage = !!useAccess().account.fleet?.manage;
  const [snapshot, setData] = useState<Fleet>();
  // A permission change must hide previous operator data before refreshing it.
  const data = snapshot?.manage && !manage ? undefined : snapshot;
  const [failed, setFailed] = useState(false);
  const [locked, setLocked] = useState('');
  const [notice, setNotice] = useState<Notice>();
  const lock = useRef(false);
  const version = useRef(0);
  const refresh = useCallback(
    async (signal?: AbortSignal) => {
      const current = ++version.current;
      try {
        const result = await request<Fleet>(
          '/api/fleet',
          l.loadError,
          undefined,
          undefined,
          signal
        );
        if (current === version.current && !signal?.aborted) {
          setData(result.manage && !manage ? undefined : result);
          setFailed(result.manage && !manage);
        }
      } catch {
        if (current === version.current && !signal?.aborted) {
          // Do not retain client project information after a failed permission check.
          setData(undefined);
          setFailed(true);
        }
      }
    },
    [l, manage]
  );

  useEffect(() => {
    const ctrl = new AbortController();
    const load = () => {
      if (!lock.current && !document.hidden) void refresh(ctrl.signal);
    };
    void refresh(ctrl.signal);
    window.addEventListener('focus', load);
    document.addEventListener('visibilitychange', load);
    const timer = window.setInterval(load, 30000);
    return () => {
      ctrl.abort();
      window.removeEventListener('focus', load);
      document.removeEventListener('visibilitychange', load);
      window.clearInterval(timer);
    };
  }, [refresh]);

  const clear = () => setNotice(undefined);
  async function save<T>(
    key: string,
    work: () => Promise<T>,
    success: string
  ): Promise<T | undefined> {
    if (lock.current || !data?.manage) return undefined;
    lock.current = true;
    // A read initiated before a change cannot overwrite its result.
    version.current++;
    setLocked(key);
    clear();
    try {
      const value = await work();
      await refresh();
      setNotice({ error: false, text: success });
      return value;
    } catch (err) {
      await refresh();
      const code = err instanceof FleetError && err.code;
      const text = code
        ? failureMessage(locale, code)
        : err instanceof Error
          ? err.message
          : l.failed;
      setNotice({ error: true, text });
      return undefined;
    } finally {
      lock.current = false;
      setLocked('');
    }
  }
  const perform = (id: string, action: Operation, extra?: { domain: string | null }) =>
    request<Site>(sitePath(id) + '/actions', l.failed, { action, ...extra });
  const run = (site: Site, action: Operation, extra?: { domain: string | null }) =>
    save(
      action,
      () => perform(site.id, action, extra),
      action === 'provision' ? l.created : l.complete
    );
  const checkAll = () =>
    save(
      'all',
      async () => {
        if (!data) return false;
        const items = data.sites.filter((x) => canRun(x, 'check'));
        let errors = 0;
        // Do not start an unbounded number of concurrent checks on one host.
        const workers = Array.from({ length: Math.min(3, items.length) }, async () => {
          let next;
          while ((next = items.shift())) {
            try {
              await perform(next.id, 'check');
            } catch {
              errors++;
            }
          }
        });
        await Promise.all(workers);
        if (errors) throw new Error(l.checkFailed);
        return true;
      },
      l.complete
    );
  return { data, failed, locked, clear, notice, save, run, checkAll, refresh };
}

export type FleetState = ReturnType<typeof useFleet>;
