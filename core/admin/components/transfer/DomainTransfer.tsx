'use client';

import { useEffect, useRef, useState } from 'react';
import { CheckCircle2, Clipboard, Download, ShieldCheck } from 'lucide-react';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import {
  alertError,
  alertWarning,
  badgeSuccess,
  btnPrimary,
  btnSecondary,
  btnSmSecondary,
  cardClass,
  cardTitleClass,
  checkboxClass,
  inputSmClass,
  labelClass,
} from '@/components/ui';
import { request, useTools } from './client';
import type { WordPressCounts } from './migration';

const methods = ['dns', 'file', 'meta', 'wordpress', 'api'] as const;
export type Method = (typeof methods)[number];
type Kind = 'wordpress' | 'feed';
type WordPressType = 'both' | 'posts' | 'pages';
type Challenge = {
  id: string;
  site: string;
  method: Method;
  target: string;
  value: string;
  expires_in: number;
};
type Proof = { detected: Kind | 'unknown'; feed_path: string | null; expires_in: number };
type Status = {
  state: 'scanning' | 'ready' | 'failed';
  error?: string;
  requests: number;
  wp_counts?: WordPressCounts;
  expires_in: number;
};
export type Stage = { id: string; until: number };

export function stageInfo({ id, expires_in }: Pick<Challenge, 'id' | 'expires_in'>): Stage {
  if (!/^[0-9a-f]{32}$/.test(id)) throw new Error('invalid_stage');
  return { id, until: Date.now() + expires_in * 1000 };
}

export function Expiry({ stage }: { stage: Stage }) {
  const { d, locale } = useTools();
  return (
    <span className="text-sm text-muted">
      {d.until} <bdi>{new Date(stage.until).toLocaleTimeString(locale)}</bdi>
    </span>
  );
}

export function WordPressSummary({ counts }: { counts: WordPressCounts }) {
  const { d, locale } = useTools();
  const metrics = {
    total: d.wpTotal,
    included: d.wpIncluded,
    skipped: d.wpSkipped,
    remaining: d.wpRemaining,
  };
  return (
    <section className={cardClass + ' p-4 sm:p-6 space-y-3 text-sm'} aria-label="WordPress">
      {(['posts', 'pages'] as const).map((kind) => {
        const row = counts[kind];
        if (!row) return null;
        return (
          <div key={kind} data-testid={'transfer-counts-' + kind}>
            <h3 className="font-semibold">{kind === 'posts' ? d.wpPosts : d.wpPages}</h3>
            <dl className="grid grid-cols-2 sm:grid-cols-4 gap-2 mt-1">
              {(['total', 'included', 'skipped', 'remaining'] as const).map((key) => (
                <div key={key}>
                  <dt className="text-muted">{metrics[key]}</dt>
                  <dd className="font-semibold tabular-nums">{row[key].toLocaleString(locale)}</dd>
                </div>
              ))}
            </dl>
          </div>
        );
      })}
      {Object.values(counts).some((row) => row.remaining > 0) && (
        <p className={alertWarning} role="alert" data-testid="transfer-incomplete">
          {d.wpIncomplete}
        </p>
      )}
    </section>
  );
}

export function Rights({
  checked,
  disabled,
  change,
}: {
  checked: boolean;
  disabled: boolean;
  change: (checked: boolean) => void;
}) {
  const { d } = useTools();
  return (
    <label className="flex items-start gap-2 text-sm cursor-pointer">
      <input
        type="checkbox"
        className={checkboxClass + ' mt-0.5 shrink-0'}
        data-testid="transfer-rights"
        checked={checked}
        disabled={disabled}
        onChange={(event) => change(event.target.checked)}
      />
      {d.rights}
    </label>
  );
}

function Code({ name, value }: { name: 'target' | 'value'; value: string }) {
  const { d, t } = useTools();
  const code = useRef<HTMLElement>(null);
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
    } catch {
      // Allow manual copy in non-secure contexts or with denied clipboard access.
      if (code.current) window.getSelection()?.selectAllChildren(code.current);
    }
  }
  return (
    <div className="flex items-start gap-1 p-2 rounded-lg bg-surface-muted">
      <code
        ref={code}
        dir="ltr"
        data-testid={'transfer-' + name}
        className="flex-1 min-w-0 p-1 whitespace-pre-wrap select-all text-start [overflow-wrap:anywhere]"
      >
        {value}
      </code>
      <button
        type="button"
        className={btnSmSecondary + ' shrink-0'}
        onClick={() => void copy()}
        aria-label={copied ? t('apiKeys.copied') : d.copy}
        title={copied ? t('apiKeys.copied') : d.copy}
      >
        {copied ? <CheckCircle2 size={15} aria-hidden /> : <Clipboard size={15} aria-hidden />}
      </button>
    </div>
  );
}

type Props = {
  stage?: Stage;
  onStage: (stage?: Stage) => void;
  onBusy: (busy: boolean) => void;
  onReady?: (site: string, id: string, signal: AbortSignal) => Promise<void>;
  onBatches?: (site: string) => void;
  verifyOnly?: {
    site?: string;
    method?: Method;
    actionLabel?: string;
    onVerified: (site: string, id: string) => void | Promise<void>;
    close: () => void;
  };
};

export default function DomainTransfer({
  stage,
  onStage,
  onBusy,
  onReady,
  onBatches,
  verifyOnly,
}: Props) {
  const { l, d, t, errorMessage } = useTools();
  const { can } = useAccess();
  const canUpload = can('media:write:own');
  const [site, setSite] = useState(verifyOnly?.site ?? '');
  const [method, setMethod] = useState<Method>(verifyOnly?.method ?? 'dns');
  const [rights, setRights] = useState(false);
  const [challenge, setChallenge] = useState<Challenge>();
  const [proof, setProof] = useState<Proof>();
  const [kind, setKind] = useState<Kind>('wordpress');
  const [wpType, setWpType] = useState<WordPressType>('both');
  const [emptyCounts, setEmptyCounts] = useState<WordPressCounts>();
  const [path, setPath] = useState('');
  const [limit, setLimit] = useState('100');
  const [media, setMedia] = useState(false);
  const [busy, setBusy] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [requests, setRequests] = useState(0);
  const [error, setError] = useState<unknown>();
  const poll = useRef<AbortController | null>(null);
  useEffect(() => () => poll.current?.abort(), []);

  async function run(action: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    onBusy(true);
    setError(undefined);
    try {
      await action();
    } catch (err) {
      if (!(err instanceof DOMException && err.name === 'AbortError')) setError(err);
    } finally {
      setBusy(false);
      onBusy(false);
    }
  }

  function cancel() {
    poll.current?.abort();
    onStage(undefined);
    setScanning(false);
    setProof(undefined);
    setChallenge(undefined);
    setError(undefined);
    setRequests(0);
    setEmptyCounts(undefined);
    setWpType('both');
    setMedia(false);
    setRights(false);
    verifyOnly?.close();
  }

  async function start() {
    if (!site.trim() || !rights) return;
    const result = await request<Challenge>('transfer/domain/challenge', 'POST', {
      site: site.trim(),
      method,
      rights,
    });
    onStage(stageInfo(result));
    setChallenge(result);
  }

  async function download() {
    const response = await apiFetch('/api/transfer/wordpress-plugin');
    if (!response.ok) throw new Error();
    const link = document.createElement('a');
    const url = URL.createObjectURL(await response.blob());
    link.href = url;
    link.download = 'mdhaps-ownership.php';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  async function verify() {
    if (!stage) return;
    const result = await request<Proof>('transfer/domain/' + stage.id + '/verify', 'POST');
    // The verification code must still be valid when the scan starts.
    // Its shorter deadline applies until the first status response.
    if (verifyOnly && challenge) {
      if (verifyOnly.site && challenge.site !== verifyOnly.site) throw new Error('site_mismatch');
      await verifyOnly.onVerified(challenge.site, stage.id);
      return;
    }
    setProof(result);
    setKind(result.detected === 'feed' ? 'feed' : 'wordpress');
    setPath(result.feed_path ?? '');
  }

  async function scan() {
    if (!stage || !challenge || !onReady) return;
    const { id } = stage;
    if (!scanning) {
      await request('transfer/domain/' + id + '/scan', 'POST', {
        kind,
        limit: Number(limit),
        media: kind === 'wordpress' && canUpload && media,
        ...(kind === 'feed' ? { feed_path: path.trim() } : { wp_type: wpType }),
      });
      setScanning(true);
    }
    const controller = new AbortController();
    poll.current = controller;
    while (!controller.signal.aborted) {
      const status = await request<Status>(
        'transfer/stage/' + id,
        'GET',
        undefined,
        controller.signal
      );
      if (controller.signal.aborted) return;
      setRequests(status.requests);
      onStage(stageInfo({ id, expires_in: status.expires_in }));
      if (status.state === 'failed') {
        setEmptyCounts(status.wp_counts);
        throw new Error(status.error || 'source_unavailable');
      }
      if (status.state === 'ready') {
        await onReady(challenge.site, id, controller.signal);
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 2000));
    }
  }

  return (
    <section className={cardClass + ' p-4 sm:p-6 space-y-4'}>
      <div className="flex items-center gap-2 flex-wrap">
        <ShieldCheck className="text-primary shrink-0" aria-hidden size={21} />
        <h2 className={cardTitleClass}>
          {challenge ? <bdi dir="ltr">{challenge.site}</bdi> : d.site}
        </h2>
        {proof && (
          <span className={badgeSuccess}>
            <CheckCircle2 size={14} aria-hidden />
            {d.verified}
          </span>
        )}
        {stage && <Expiry stage={stage} />}
      </div>
      {!challenge ? (
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void run(start);
          }}
        >
          <p className="text-sm text-muted">{d.hint}</p>
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="min-w-0">
              <span className={labelClass}>{d.address}</span>
              <input
                className={inputSmClass}
                data-testid="transfer-site"
                dir="ltr"
                value={site}
                readOnly={!!verifyOnly?.site}
                maxLength={2048}
                autoComplete="off"
                autoCapitalize="none"
                spellCheck={false}
                placeholder="https://example.org/blog"
                required
                disabled={busy}
                onChange={(e) => {
                  setSite(e.target.value);
                  setRights(false);
                }}
              />
            </label>
            <label className="min-w-0">
              <span className={labelClass}>{d.method}</span>
              <select
                className={inputSmClass}
                data-testid="transfer-method"
                value={method}
                disabled={busy}
                onChange={(e) => setMethod(e.target.value as Method)}
              >
                {methods.map((key) => (
                  <option key={key} value={key}>
                    {d[key]}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <Rights checked={rights} disabled={busy} change={setRights} />
          <button
            className={btnPrimary}
            data-testid="transfer-challenge"
            disabled={busy || !rights || !site.trim()}
          >
            {d.request}
          </button>
          {verifyOnly && (
            <button
              className={btnSecondary + ' ms-2'}
              type="button"
              disabled={busy}
              onClick={cancel}
            >
              {t('common.cancel')}
            </button>
          )}
        </form>
      ) : (
        <>
          {!proof ? (
            <div className="text-sm space-y-3">
              <p>
                {d[challenge.method]} · {d[`${challenge.method}Hint`]}
              </p>
              {challenge.method === 'wordpress' && (
                <button
                  className={btnSecondary}
                  type="button"
                  disabled={busy}
                  data-testid="transfer-plugin"
                  onClick={() => void run(download)}
                >
                  <Download size={16} aria-hidden />
                  mdhaps-ownership.php
                </button>
              )}
              {challenge.method === 'wordpress' && /^https:\/\//.test(challenge.site) && (
                <a
                  href={
                    challenge.site.replace(/\/$/, '') +
                    '/wp-admin/options-general.php?page=mdhaps-ownership'
                  }
                  rel="noopener noreferrer"
                  referrerPolicy="no-referrer"
                  target="_blank"
                  data-testid="wp-owner-settings"
                  className="block text-primary underline [overflow-wrap:anywhere]"
                >
                  WordPress ↗ <bdi>{challenge.site}</bdi>
                </a>
              )}
              <Code name="target" value={challenge.target} />
              <Code name="value" value={challenge.value} />
              <p className="text-muted">{d.remove}</p>
            </div>
          ) : scanning ? (
            <div role="status" className="text-sm space-y-3">
              <p>
                {d.requests} · {requests}
              </p>
              {busy && <progress className="w-full h-2 accent-primary" aria-label={d.requests} />}
            </div>
          ) : (
            <form
              id="transfer-scan"
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                void run(scan);
              }}
            >
              <p className="text-sm text-muted">{d.scanHint}</p>
              <div className="grid sm:grid-cols-2 gap-3">
                <label className="min-w-0">
                  <span className={labelClass}>{l.format}</span>
                  <select
                    className={inputSmClass}
                    data-testid="transfer-kind"
                    value={kind}
                    disabled={busy}
                    onChange={(event) => {
                      setKind(event.target.value as Kind);
                      setMedia(false);
                    }}
                  >
                    <option value="wordpress">WordPress REST API</option>
                    <option value="feed">RSS / Atom / JSON Feed</option>
                  </select>
                </label>
                <label className="min-w-0">
                  <span className={labelClass}>{d.limit}</span>
                  <input
                    className={inputSmClass}
                    type="number"
                    min={1}
                    max={1000}
                    required
                    data-testid="transfer-limit"
                    disabled={busy}
                    value={limit}
                    onChange={(event) => setLimit(event.target.value)}
                  />
                </label>
              </div>
              {kind === 'feed' ? (
                <label className="block">
                  <span className={labelClass}>{d.path}</span>
                  <input
                    className={inputSmClass}
                    dir="ltr"
                    placeholder="/blog/feed/"
                    required
                    maxLength={2048}
                    pattern="/[^?#]*"
                    data-testid="transfer-path"
                    value={path}
                    disabled={busy}
                    onChange={(event) => setPath(event.target.value)}
                  />
                </label>
              ) : (
                <>
                  <label className="block">
                    <span className={labelClass}>{d.wpType}</span>
                    <select
                      data-testid="transfer-wp-type"
                      className={inputSmClass}
                      value={wpType}
                      disabled={busy}
                      onChange={(event) => setWpType(event.target.value as WordPressType)}
                    >
                      <option value="both">{d.wpBoth}</option>
                      <option value="posts">{d.wpPosts}</option>
                      <option value="pages">{d.wpPages}</option>
                    </select>
                  </label>
                  {canUpload && (
                    <label className="flex gap-2 items-start text-sm">
                      <input
                        type="checkbox"
                        className={checkboxClass + ' mt-0.5 shrink-0'}
                        data-testid="transfer-photo"
                        checked={media}
                        disabled={busy}
                        onChange={(e) => setMedia(e.target.checked)}
                      />
                      {d.photo}
                    </label>
                  )}
                </>
              )}
            </form>
          )}
          <div className="flex flex-wrap gap-2">
            {!proof ? (
              <button
                className={btnPrimary}
                type="button"
                disabled={busy}
                data-testid="transfer-verify"
                onClick={() => void run(verify)}
              >
                {verifyOnly?.actionLabel ? d.verify + ' · ' + verifyOnly.actionLabel : d.verify}
              </button>
            ) : !scanning ? (
              <button
                className={btnPrimary}
                form="transfer-scan"
                data-testid="transfer-scan"
                disabled={busy}
              >
                {d.scan}
              </button>
            ) : (
              !!error &&
              !emptyCounts && (
                <button
                  className={btnSecondary}
                  type="button"
                  data-testid="transfer-resume"
                  disabled={busy}
                  onClick={() => void run(scan)}
                >
                  {l.recheck}
                </button>
              )
            )}
            {proof && kind === 'wordpress' && !scanning && onBatches && (
              <button
                type="button"
                className={btnSecondary}
                data-testid="transfer-use-batches"
                disabled={busy}
                onClick={() => onBatches(challenge.site)}
              >
                {d.wpBatches}
              </button>
            )}
            <button
              type="button"
              className={btnSecondary}
              data-testid="transfer-cancel"
              disabled={busy && !scanning}
              onClick={cancel}
            >
              {t('common.cancel')}
            </button>
          </div>
        </>
      )}
      {busy && !scanning && (
        <p role="status" className="text-sm text-muted">
          {t('common.loading')}
        </p>
      )}
      {emptyCounts && <WordPressSummary counts={emptyCounts} />}
      {!!error && (
        <p role="alert" className={alertError}>
          {errorMessage(error)}
        </p>
      )}
    </section>
  );
}
