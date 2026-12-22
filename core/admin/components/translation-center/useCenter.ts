'use client';

import { useEffect, useState } from 'react';
import { apiFetch } from '@/lib/api';
import { subscribeToTranslations } from '@/lib/translationUpdates';
import type { Center } from './model';

type Result = { query: string; data?: Center; failed?: boolean };

export function useCenter(query: string | null) {
  const [result, setResult] = useState<Result>();
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!query) return;
    const currentQuery = query;
    const path = '/api/i18n/center?' + currentQuery;
    let disposed = false;
    let again = false;
    let lastPayload: string | undefined;
    let request: AbortController | undefined;
    async function load() {
      if (request) {
        again = true;
        return;
      }
      request = new AbortController();
      setBusy(true);
      let keep = true;
      try {
        const response = await apiFetch(path, { signal: request.signal });
        keep = response.status !== 403 && response.status !== 401;
        if (!response.ok) throw new Error();
        // Polling a large matrix should not rebuild all the cells when nothing changed.
        const payload = await response.text();
        if (!disposed && payload !== lastPayload) {
          const data: Center = JSON.parse(payload);
          lastPayload = payload;
          setResult({ query: currentQuery, data });
        }
      } catch {
        lastPayload = undefined;
        if (!disposed)
          setResult((prev) => ({
            query: currentQuery,
            failed: true,
            data: keep && prev?.query === query ? prev?.data : undefined,
          }));
      } finally {
        request = undefined;
        if (!disposed) {
          setBusy(false);
          if (again) {
            again = false;
            void load();
          }
        }
      }
    }
    void load();
    // Returning to the tab commonly emits visibilitychange and focus together.
    let timer: number | undefined;
    const stop = subscribeToTranslations(() => {
      window.clearTimeout(timer);
      timer = window.setTimeout(load, 75);
    });
    return () => {
      disposed = true;
      stop();
      window.clearTimeout(timer);
      request?.abort();
    };
  }, [query, attempt]);
  const current = result?.query === query ? result : undefined;
  return {
    data: current?.data,
    previous: result?.data,
    failed: current?.failed,
    busy,
    refresh: () => setAttempt((v) => v + 1),
  };
}
