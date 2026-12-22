'use client';

import { useEffect, useRef, useState } from 'react';
import { apiFetch } from '@/lib/api';

export type Scan = {
  state: 'running' | 'ready' | 'failed';
  mode: 'full' | 'incremental';
  processed: number;
  total: number;
  generation: string | null;
  updated_at: string | null;
};

type Report<T> = { result?: T; scan?: Scan; error?: boolean };

async function get(path: string, signal: AbortSignal) {
  const response = await apiFetch('/api/site-audit' + path, { signal });
  if (!response.ok) throw Error();
  const data = await response.json();
  const scan: Scan | undefined = data.audit_status;
  if (!scan || !['running', 'ready', 'failed'].includes(scan.state)) throw Error();
  if (response.status === 202 && scan.state === 'ready') throw Error();
  return { data, scan, pending: response.status === 202 };
}

// Only wait in a visible tab. The job belongs to the server and outlives this view.
function pause(signal: AbortSignal, delay: number) {
  return new Promise<void>((resolve) => {
    function finish() {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', wake);
      signal.removeEventListener('abort', finish);
      resolve();
    }
    function wake() {
      if (!document.hidden) finish();
    }
    const timer = window.setTimeout(wake, delay);
    document.addEventListener('visibilitychange', wake);
    signal.addEventListener('abort', finish, { once: true });
    if (signal.aborted) finish();
  });
}

export async function readReport<T>(
  path: string,
  signal: AbortSignal,
  refresh: boolean,
  progress: (view: Report<T>) => void
): Promise<Report<T>> {
  const url = path + '&background=true';
  let response = await get(url + (refresh ? '&refresh=true' : ''), signal);
  let delay = 750;
  for (;;) {
    const view = {
      result: response.pending ? undefined : (response.data as T),
      scan: response.scan,
    };
    if (response.scan.state !== 'running') return view;
    progress(view);
    await pause(signal, delay);
    signal.throwIfAborted();
    delay = Math.min(5000, Math.ceil(delay * 1.5));
    const { scan } = await get('/status', signal);
    // A new generation may already be available while another batch is being checked.
    if (
      scan.state === 'ready' ||
      (scan.generation && scan.generation !== response.scan.generation)
    ) {
      response = await get(url, signal);
    } else {
      response = { ...response, scan };
    }
  }
}

export function useReport<T>(url: string, revision: number) {
  const previous = useRef(revision);
  const [data, setData] = useState<Report<T> & { url: string; revision: number }>();
  useEffect(() => {
    if (!url) return;
    const controller = new AbortController();
    const { signal } = controller;
    const force = previous.current !== revision;
    previous.current = revision;
    let busy = false;
    let generation: string | null = null;

    function update(view: Report<T>) {
      if (signal.aborted) return;
      setData((old) => ({
        url,
        revision,
        ...view,
        result: view.result ?? (view.scan && old?.url === url ? old.result : undefined),
      }));
    }
    async function load(refresh: boolean, checkOnly = false) {
      if (busy) return;
      busy = true;
      try {
        if (url.startsWith('/catalog?')) {
          // The selector is available even before the first report has finished.
          const response = await apiFetch('/api/site-audit' + url, { signal });
          if (!response.ok) throw Error();
          update({ result: await response.json() });
        } else {
          if (checkOnly) {
            const { scan } = await get('/status', signal);
            if (scan.state === 'ready' && scan.generation === generation) return;
          }
          const report = await readReport<T>(url, signal, refresh, update);
          generation = report.scan?.state === 'ready' ? report.scan.generation : null;
          update(report);
        }
      } catch {
        generation = null;
        update({ error: true });
      } finally {
        busy = false;
      }
    }
    void load(force);
    function resume() {
      if (!document.hidden) void load(false);
    }
    // An editor may change a translation while someone else is reading the report.
    // Probe for another generation without repeatedly fetching a large map.
    const timer = window.setInterval(() => {
      if (generation && !document.hidden) void load(false, true);
    }, 30000);
    document.addEventListener('visibilitychange', resume);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', resume);
    };
  }, [url, revision]);
  const current = data?.url === url ? data : undefined;
  const loading = !!url && (!current || current.revision !== revision);
  return {
    result: current?.result,
    error: !loading && current?.error,
    scan: current?.scan,
    loading,
    busy: loading || current?.scan?.state === 'running',
  };
}
