'use client';

import { useRef, useState } from 'react';
import { FolderOpen, Upload } from 'lucide-react';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import { alertError, badgeMuted, btnPrimary, btnSecondary, cardClass } from '@/components/ui';

import { request } from './client';
import { mediaLabels } from './mediaLabels';

type Links = Record<string, string>;

type Props = {
  urls: string[];
  disabled: boolean;
  value: Links;
  onChange: (value: Links) => void;
  onBusy?: (busy: boolean) => void;
};

type Match = { file: File; digest: string; sources: string[] };
type Progress = { action: 'checking' | 'uploading'; count: number; total: number };

const maxBytes = 8 * 1024 * 1024;
const mediaPath = /^media\/([a-f0-9]{64})\.(png|jpg|gif|webp)$/;

function local(url: unknown): url is string {
  return (
    typeof url === 'string' &&
    /^\/uploads\/(?:[\p{L}\p{N}_-][\p{L}\p{N} _-]*\/)*[\p{L}\p{N}_-][\p{L}\p{N} _.-]*\.(?:jpe?g|png|gif|webp)$/iu.test(
      url
    )
  );
}

async function matches(files: File[], urls: Set<string>): Promise<Match[]> {
  const maps = files.filter((file) => /^[^/]+\/media-map\.json$/.test(file.webkitRelativePath));
  const map = maps[0];
  if (maps.length !== 1 || map.size > maxBytes) throw new Error();
  const links: unknown = JSON.parse(await map.text());
  if (
    !links ||
    typeof links !== 'object' ||
    Array.isArray(links) ||
    Object.keys(links).length > 1000
  ) {
    throw new Error();
  }
  const directory = map.webkitRelativePath.slice(0, -map.name.length);
  const byPath = new Map(files.map((file) => [file.webkitRelativePath, file]));
  const byDigest = new Map<string, Match>();
  for (const [source, path] of Object.entries(links)) {
    if (!urls.has(source)) continue;
    const match = typeof path === 'string' && mediaPath.exec(path);
    const file = byPath.get(directory + path);
    if (!match || !file || !file.size || file.size > maxBytes) throw new Error();
    const digest = match[1];
    const current = byDigest.get(digest);
    if (current && current.file !== file) throw new Error();
    const group = current ?? { file, digest, sources: [] };
    group.sources.push(source);
    byDigest.set(digest, group);
  }
  return [...byDigest.values()];
}

async function verify({ file, digest }: Match) {
  const data = await file.arrayBuffer();
  const hash = await crypto.subtle.digest('SHA-256', data);
  const actual = Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, '0')).join('');
  if (actual !== digest) throw new Error();
  // Check the actual signature as well as the extension supplied by the local map.
  const head = String.fromCharCode(...new Uint8Array(data, 0, Math.min(data.byteLength, 12)));
  const valid =
    (file.name.endsWith('.png') && head.startsWith('\x89PNG\r\n\x1a\n')) ||
    (file.name.endsWith('.jpg') && head.startsWith('\xff\xd8\xff')) ||
    (file.name.endsWith('.gif') && /^GIF8[79]a/.test(head)) ||
    (file.name.endsWith('.webp') && head.startsWith('RIFF') && head.endsWith('WEBP'));
  if (!valid) throw new Error();
}

async function upload(file: File): Promise<string> {
  const data = new FormData();
  data.append('file', file);
  const response = await apiFetch('/api/media/upload', { method: 'POST', body: data });
  if (!response.ok) throw new Error();
  const { url } = await response.json();
  if (!local(url)) throw new Error();
  return url;
}

export default function MediaTransfer({ urls, disabled, value, onChange, onBusy }: Props) {
  const { locale, t } = useI18n();
  const { can } = useAccess();
  const labels = mediaLabels[locale];
  const allowed = can('media:write:own') || can('media:write');
  const [groups, setGroups] = useState<Match[]>([]);
  const [consent, setConsent] = useState(false);
  const [progress, setProgress] = useState<Progress>();
  const [message, setMessage] = useState<'invalid' | 'missing' | 'failed' | 'secure'>();
  const working = useRef(false);
  const blocked = disabled || !!progress || !allowed;
  const sources = new Set(urls);
  const linked = new Set(urls.filter((source) => local(value[source])));
  const pending = groups.filter((group) =>
    group.sources.some((source) => sources.has(source) && !linked.has(source))
  );
  const recognized = new Set([
    ...linked,
    ...pending.flatMap((group) => group.sources).filter((source) => sources.has(source)),
  ]);

  function finish() {
    working.current = false;
    setProgress(undefined);
    onBusy?.(false);
  }

  async function choose(files: File[]) {
    if (!files.length || blocked || working.current) return;
    working.current = true;
    onBusy?.(true);
    setConsent(false);
    setGroups([]);
    setMessage(undefined);
    setProgress({ action: 'checking', count: 0, total: 0 });
    try {
      if (!globalThis.crypto?.subtle) {
        setMessage('secure');
        return;
      }
      const found = await matches(files, sources);
      for (const [index, group] of found.entries()) {
        setProgress({ action: 'checking', count: index, total: found.length });
        await verify(group);
      }
      if (!found.length) setMessage('missing');
      setGroups(found);
    } catch {
      setMessage('invalid');
    } finally {
      finish();
    }
  }

  async function transfer() {
    if (blocked || working.current || !consent || !pending.length) return;
    working.current = true;
    onBusy?.(true);
    setMessage(undefined);
    const next = { ...value };
    let count = 0;
    setProgress({ action: 'uploading', count, total: pending.length });
    try {
      const { items } = await request<{ items: Links }>('transfer/media-lookup', 'POST', {
        digests: pending.map((group) => group.digest),
      });
      for (const { file, digest, sources: related } of pending) {
        const url = local(items[digest]) ? items[digest] : await upload(file);
        for (const source of related) {
          if (sources.has(source) && !linked.has(source)) next[source] = url;
        }
        count++;
        setProgress({ action: 'uploading', count, total: pending.length });
      }
    } catch {
      setMessage('failed');
    } finally {
      setConsent(false);
      // Recheck the preview once, including any successes before a failed upload.
      if (count) onChange(next);
      finish();
    }
  }

  return (
    <details className={cardClass + ' p-4'} data-testid="transfer-media">
      <summary className="cursor-pointer font-semibold text-foreground">
        {labels.title}{' '}
        <span className={badgeMuted}>
          {recognized.size} / {sources.size}
        </span>
      </summary>
      <div className="mt-3 space-y-3 text-sm">
        <p className="text-muted">{labels.help}</p>
        <p role="status" data-testid="transfer-media-status">
          {progress ? (
            <>
              {labels[progress.action]}{' '}
              {!!progress.total && (
                <bdi>
                  {progress.count} / {progress.total}
                </bdi>
              )}
            </>
          ) : (
            <>
              {labels.linked}{' '}
              <bdi>
                {linked.size} / {sources.size}
              </bdi>
            </>
          )}
        </p>
        {!allowed ? (
          <p>{t('access.denied')}</p>
        ) : (
          <>
            <label
              className={
                btnSecondary +
                ' cursor-pointer focus-within:ring-2 focus-within:ring-primary has-[:disabled]:opacity-60'
              }
            >
              <FolderOpen size={16} aria-hidden />
              {labels.choose}
              <input
                className="sr-only"
                data-testid="transfer-media-folder"
                type="file"
                webkitdirectory=""
                multiple
                disabled={blocked}
                onChange={(event) => {
                  const files = Array.from(event.currentTarget.files ?? []);
                  event.currentTarget.value = '';
                  void choose(files);
                }}
              />
            </label>
            {!!pending.length && (
              <>
                <label className="flex items-start gap-2">
                  <input
                    className="mt-1 accent-primary"
                    type="checkbox"
                    data-testid="transfer-media-consent"
                    checked={consent}
                    disabled={blocked}
                    onChange={(event) => setConsent(event.target.checked)}
                  />
                  {labels.consent}
                </label>
                <button
                  className={btnPrimary}
                  type="button"
                  disabled={blocked || !consent}
                  data-testid="transfer-media-upload"
                  onClick={() => void transfer()}
                >
                  <Upload size={16} aria-hidden />
                  {labels.apply} ({pending.length})
                </button>
              </>
            )}
          </>
        )}
        {message && (
          <p role="alert" className={alertError}>
            {labels[message]}
          </p>
        )}
      </div>
    </details>
  );
}
