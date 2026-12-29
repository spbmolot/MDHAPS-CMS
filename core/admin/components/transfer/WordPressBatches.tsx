'use client';

import { useEffect, useState } from 'react';
import { ArrowLeft, CheckCircle2, Layers, Pause, Play, RefreshCw, ShieldCheck } from 'lucide-react';

import { useAccess } from '@/lib/access';
import {
  alertError,
  alertWarning,
  btnDanger,
  btnPrimary,
  btnSecondary,
  btnSmSecondary,
  cardClass,
  cardTitleClass,
  checkboxClass,
  inputSmClass,
  labelClass,
} from '@/components/ui';

import { request } from './client';
import DomainTransfer, { Expiry, type Stage } from './DomainTransfer';
import {
  actions,
  jobPath,
  jobsPath,
  needsProof,
  useWordPress,
  type WordPressJob as Job,
  type JobAction,
} from './wordpress';
import WordPressReport from './WordPressReport';

type Props = {
  stage?: Stage;
  onStage: (stage?: Stage) => void;
  verifiedSite?: string;
  onVerified: (site?: string) => void;
  onAssign: () => void;
  onBusy: (busy: boolean) => void;
};
type Options = { wp_type: Job['wp_type']; batch_size: number; media: boolean };

function Setup({ submit, busy }: { submit: (opts: Options) => void; busy: boolean }) {
  const { w, d } = useWordPress();
  const { can } = useAccess();
  const canUpload = can('media:write:own');
  const [kind, setKind] = useState<Job['wp_type']>('both');
  const [batch, setBatch] = useState('50');
  const [media, setMedia] = useState(false);
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        submit({ wp_type: kind, batch_size: Number(batch), media: canUpload && media });
      }}
    >
      <p className="text-sm text-muted">{w.setup}</p>
      <div className="grid sm:grid-cols-2 gap-3">
        <label className="min-w-0">
          <span className={labelClass}>{d.wpType}</span>
          <select
            className={inputSmClass}
            data-testid="wp-type"
            value={kind}
            disabled={busy}
            onChange={(event) => setKind(event.target.value as Job['wp_type'])}
          >
            <option value="both">{d.wpBoth}</option>
            <option value="posts">{d.wpPosts}</option>
            <option value="pages">{d.wpPages}</option>
          </select>
        </label>
        <label className="min-w-0">
          <span className={labelClass}>{w.size}</span>
          <input
            className={inputSmClass}
            data-testid="wp-batch-size"
            type="number"
            min={1}
            max={50}
            required
            value={batch}
            disabled={busy}
            onChange={(event) => setBatch(event.target.value)}
          />
        </label>
      </div>
      {canUpload && (
        <label className="flex gap-2 items-start text-sm">
          <input
            data-testid="wp-media"
            className={checkboxClass + ' shrink-0 mt-0.5'}
            type="checkbox"
            checked={media}
            disabled={busy}
            onChange={(event) => setMedia(event.target.checked)}
          />
          {w.photos}
        </label>
      )}
      <button data-testid="wp-start" className={btnPrimary} disabled={busy}>
        <Layers size={16} aria-hidden />
        {w.start}
      </button>
    </form>
  );
}

function JobTitle({ job }: { job: Job }) {
  const { w, locale, d, t } = useWordPress();
  const label = { posts: d.wpPosts, pages: d.wpPages, both: d.wpBoth }[job.wp_type];
  return (
    <div className="space-y-1 min-w-0">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <bdi dir="ltr" className="font-semibold min-w-0">
          {job.site}
        </bdi>
        <span
          data-testid="wp-status"
          className={
            'text-xs font-semibold rounded-full px-2 py-1 ' +
            (job.status === 'paused'
              ? 'text-warning bg-warning/10'
              : job.status === 'completed'
                ? 'text-success bg-success/10'
                : job.status === 'cancelled'
                  ? 'text-muted bg-surface-muted'
                  : 'text-primary bg-primary/10')
          }
        >
          {w[job.status]}
        </span>
      </div>
      <p className="text-muted text-sm">
        {label} {job.media ? ' · ' + w.image : ''} · {w[job.phase]}
      </p>
      <p className="text-xs text-muted">
        {t('dashboard.lastUpdated')} <bdi>{new Date(job.updated_at).toLocaleString(locale)}</bdi>
      </p>
    </div>
  );
}

function Summary({ job }: { job: Job }) {
  const { w, d, locale, describe } = useWordPress();
  const metrics = [
    [
      w.processed,
      job.processed.toLocaleString(locale) +
        (job.total ? ' / ' + job.total.toLocaleString(locale) : ''),
    ],
    [w.batches, job.batches.toLocaleString(locale)],
    [d.requests, job.requests.toLocaleString(locale)],
  ];
  return (
    <div className="space-y-3 text-sm">
      <JobTitle job={job} />
      <dl className="grid grid-cols-2 sm:grid-cols-3 gap-2" data-testid="wp-progress">
        {metrics.map(([label, value], i) => (
          <div
            key={label}
            className={
              'min-w-0 rounded-xl bg-surface-muted p-3 ' +
              (i === 0 ? 'col-span-2 sm:col-span-1' : '')
            }
          >
            <dt className="text-muted">{label}</dt>
            <dd className="text-lg font-semibold tabular-nums">
              <bdi>{value}</bdi>
            </dd>
          </div>
        ))}
      </dl>
      {(job.total > 0 || job.status === 'running') && (
        <progress
          aria-label={w.processed}
          value={job.total ? Math.min(job.total, job.processed) : undefined}
          max={Math.max(job.total, 1)}
          className="block w-full h-2 accent-primary"
        />
      )}
      <dl className="flex flex-wrap gap-3 text-sm">
        {Object.entries(job.counts).map(
          ([state, count]) =>
            count > 0 && (
              <div key={state} className="inline-flex flex-wrap gap-1">
                <dt
                  className={
                    ['conflict', 'edited', 'missing'].includes(state)
                      ? 'text-warning'
                      : 'text-muted'
                  }
                >
                  {describe(state)}
                </dt>
                <dd className="font-semibold tabular-nums">{count.toLocaleString(locale)}</dd>
              </div>
            )
        )}
      </dl>
    </div>
  );
}

function Approval({
  job,
  choice,
  accept,
  close,
  busy,
}: {
  job: Job;
  choice: JobAction;
  accept: () => void;
  close: () => void;
  busy: boolean;
}) {
  const { w, t, action } = useWordPress();
  return (
    <section
      className="space-y-3 text-sm rounded-xl border border-border p-4"
      data-testid="wp-approval"
    >
      {choice === 'cancel' && <p>{w.stop}</p>}
      {(choice === 'apply' || (choice === 'resume' && job.phase === 'apply')) && <p>{w.confirm}</p>}
      {job.media && (choice === 'apply' || (choice === 'resume' && job.phase === 'apply')) && (
        <p className={alertWarning}>{w.photos}</p>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          disabled={busy}
          data-testid="wp-confirm"
          type="button"
          className={choice === 'cancel' ? btnDanger : btnPrimary}
          onClick={accept}
        >
          {action[choice]}
        </button>
        <button
          disabled={busy}
          data-testid="wp-close"
          type="button"
          className={btnSecondary}
          onClick={close}
        >
          {t('common.close')}
        </button>
      </div>
    </section>
  );
}

export default function WordPressBatches(props: Props) {
  const { stage, verifiedSite, onStage, onVerified, onAssign, onBusy } = props;
  const { w, t, d, l, action, explain } = useWordPress();
  const [jobs, setJobs] = useState<Job[]>();
  const [job, setJob] = useState<Job>();
  const [creating, setCreating] = useState(!!verifiedSite);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const [readError, setReadError] = useState<unknown>();
  const [refresh, setRefresh] = useState(0);
  const [choice, setChoice] = useState<JobAction>();
  const [expired, setExpired] = useState(false);
  const [unknownResult, setUnknownResult] = useState(false);
  const path = job && jobPath(job);

  // Never repeat a write while polling or after a connection failure. A
  // later GET reconciles a lost response with committed server-side work.
  useEffect(() => {
    if (creating || busy || choice || unknownResult) return;
    const controller = new AbortController();
    const { signal } = controller;
    let timer: number | undefined;
    async function read() {
      try {
        let running = false;
        if (path) {
          const current = await request<Job>(path, 'GET', undefined, signal);
          if (signal.aborted) return;
          setJob(current);
          running = current.status === 'running';
        } else {
          const result = await request<{ jobs: Job[] }>(jobsPath, 'GET', undefined, signal);
          if (signal.aborted) return;
          setJobs(result.jobs);
          running = result.jobs.some((j) => j.status === 'running');
        }
        setReadError(undefined);
        if (running) timer = window.setTimeout(read, path ? 2500 : 5000);
      } catch (err) {
        if (!signal.aborted) setReadError(err);
      }
    }
    void read();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [path, busy, choice, creating, refresh, unknownResult]);

  useEffect(() => {
    if (!stage || !verifiedSite) return;
    const timer = window.setTimeout(() => setExpired(true), Math.max(stage.until - Date.now(), 0));
    return () => window.clearTimeout(timer);
  }, [stage, verifiedSite]);

  function clear() {
    onStage(undefined);
    onVerified(undefined);
    setExpired(false);
    setError(undefined);
    setChoice(undefined);
    setCreating(false);
  }

  function history() {
    clear();
    setReadError(undefined);
    setJobs(undefined);
    setJob(undefined);
    setUnknownResult(false);
    setRefresh((n) => n + 1);
  }

  async function submit(command: JobAction | 'start', options?: Options, renewed?: string) {
    if (busy || unknownResult || (command !== 'start' && !path)) return;
    const proof = renewed ?? (verifiedSite && stage?.id);
    if (proof) onAssign();
    setBusy(true);
    onBusy(true);
    setError(undefined);
    try {
      const result = await request<Job>(
        command === 'start' ? jobsPath : path + '/' + command,
        'POST',
        {
          ...options,
          ...(proof ? { stage_id: proof } : {}),
          ...(command === 'resume' && job
            ? { expected_generation: job.generation, expected_phase: job.phase }
            : {}),
          ...(['start', 'apply', 'cancel'].includes(command) ||
          (command === 'resume' && job?.phase === 'apply' && !renewed)
            ? { confirm: true }
            : {}),
        }
      );
      clear();
      setReadError(undefined);
      setJob(result);
    } catch (err) {
      const code = err instanceof Error ? err.message : 'failed';
      setError(err);
      if (
        [
          'proof_expired',
          'proof_failed',
          'invalid_stage',
          'stage_missing',
          'transfer_limit',
          'site_mismatch',
        ].includes(code)
      ) {
        onVerified(undefined);
        onStage(undefined);
        setExpired(false);
        // A verified code can expire before the job accepts it. Start with
        // a fresh challenge and require the operator to reassert ownership.
        setRefresh((n) => n + 1);
        if (job && command !== 'start') {
          setJob({ ...job, proof_valid: false });
          setChoice(command);
        }
      } else {
        setUnknownResult(true);
      }
    } finally {
      setBusy(false);
      onBusy(false);
    }
  }

  function choose(command: JobAction) {
    if (!job) return;
    if (
      command === 'apply' ||
      command === 'cancel' ||
      (command === 'resume' && job.phase === 'apply') ||
      (command !== 'pause' && needsProof(job))
    ) {
      setChoice(command);
    } else {
      void submit(command);
    }
  }

  const showVerification =
    creating || (!!choice && choice !== 'cancel' && !!job && needsProof(job));
  // Explicitly resume only an inventory or comparison. Keep a separate approval
  // before any draft or attachment can be written.
  const resumeRead =
    choice === 'resume' &&
    job &&
    (job.phase === 'inventory' || job.phase === 'recheck') &&
    Number.isSafeInteger(job.generation);
  const running = jobs?.some((item) => item.status === 'running');
  const showHistory = !job && !creating;

  function verifyAgain() {
    onVerified(undefined);
    onStage(undefined);
    setExpired(false);
    setError(undefined);
  }

  return (
    <div className="space-y-4 min-w-0" data-testid="wp-batches">
      <section className={cardClass + ' p-4 sm:p-6 space-y-4 min-w-0'}>
        <header className="flex justify-between gap-3 items-center flex-wrap">
          <h2 className={cardTitleClass + ' flex gap-2 items-center min-w-0'}>
            <Layers aria-hidden className="text-primary shrink-0" size={20} />
            {d.wpBatches}
          </h2>
          {!showHistory && (
            <button
              data-testid="wp-history"
              disabled={busy}
              className={btnSmSecondary}
              type="button"
              onClick={history}
            >
              <ArrowLeft aria-hidden size={14} className="rtl:rotate-180" />
              {w.history}
            </button>
          )}
        </header>
        {showHistory && (
          <>
            <p className="text-sm text-muted">{w.intro}</p>
            <button
              className={btnPrimary}
              type="button"
              data-testid="wp-new"
              disabled={!jobs || !!running || !!readError}
              onClick={() => setCreating(true)}
            >
              {l.restart}
            </button>
            {running && <p className="text-sm text-muted">{w.busy}</p>}
            <div className="flex gap-2 items-center justify-between border-t border-border pt-4">
              <h3 className="font-semibold text-sm">{w.history}</h3>
              <button
                type="button"
                data-testid="wp-refresh"
                className={btnSmSecondary}
                onClick={history}
              >
                <RefreshCw aria-hidden size={14} />
                {t('dashboard.refresh')}
              </button>
            </div>
            {!readError && !jobs && (
              <p role="status" className="text-muted text-sm">
                {t('common.loading')}
              </p>
            )}
            {jobs?.length === 0 && <p className="text-muted text-sm">{l.empty}</p>}
            {jobs?.map((item) => (
              <button
                className="block rounded-xl border border-border p-3 hover:bg-surface-muted transition-colors text-start w-full text-sm"
                type="button"
                key={item.id}
                data-testid="wp-job"
                onClick={() => {
                  setReadError(undefined);
                  setJob(item);
                }}
              >
                <JobTitle job={item} />
              </button>
            ))}
          </>
        )}
        {job && (
          <>
            <Summary job={job} />
            {job.error && !error && !verifiedSite && (
              <p role="alert" className={alertWarning}>
                {explain(job.error)}
              </p>
            )}
            {job.status === 'running' && (
              <p role="status" className="text-sm text-muted">
                {w.intro}
              </p>
            )}
            {(job.status === 'ready' || job.status === 'completed') && (
              <p className="text-muted text-sm">{w.launch}</p>
            )}
            {job.status === 'cancelled' && <p className="text-muted text-sm">{d.cleanup}</p>}
            {!choice && !unknownResult && !readError && (
              <>
                {job.status !== 'cancelled' &&
                  job.status !== 'running' &&
                  job.error !== 'proof_expired' &&
                  !error &&
                  needsProof(job) && <p className="text-muted text-sm">{w.renew}</p>}
                <div className="flex flex-wrap gap-2">
                  {actions(job).map((key, i) => (
                    <button
                      type="button"
                      data-testid={'wp-' + key}
                      className={i === 0 ? btnPrimary : btnSecondary}
                      disabled={busy}
                      key={key}
                      onClick={() => choose(key)}
                    >
                      {key === 'resume' ? (
                        <Play size={15} aria-hidden />
                      ) : key === 'pause' ? (
                        <Pause size={15} aria-hidden />
                      ) : key === 'recheck' ? (
                        <RefreshCw size={15} aria-hidden />
                      ) : null}
                      {action[key]}
                    </button>
                  ))}
                </div>
              </>
            )}
          </>
        )}
        {!!readError && (
          <div className={alertError + ' space-y-2'} role="alert">
            <p>{explain(readError)}</p>
            {!showHistory && (
              <button
                type="button"
                className={btnSmSecondary}
                onClick={() => setRefresh((n) => n + 1)}
              >
                {t('dashboard.refresh')}
              </button>
            )}
          </div>
        )}
        {!!error && (
          <div className={alertError + ' space-y-2'} role="alert">
            <p>{explain(error)}</p>
            {unknownResult && (
              <button type="button" className={btnSmSecondary} onClick={history}>
                {t('dashboard.refresh')}
              </button>
            )}
          </div>
        )}
        {busy && (
          <p role="status" className="text-sm text-muted">
            {t('common.loading')}
          </p>
        )}
        {!unknownResult && showVerification && verifiedSite && stage && (
          <>
            <div className="flex items-center flex-wrap gap-2 text-sm">
              {expired ? (
                <ShieldCheck aria-hidden size={16} />
              ) : (
                <CheckCircle2 className="text-success" size={16} aria-hidden />
              )}
              <bdi dir="ltr">{verifiedSite}</bdi>
              {!expired && (
                <>
                  <span className="text-success">{d.verified}</span>
                  <Expiry stage={stage} />
                </>
              )}
            </div>
            {expired ? (
              <button type="button" disabled={busy} className={btnSecondary} onClick={verifyAgain}>
                {w.renew}
              </button>
            ) : (
              creating && <Setup submit={(opts) => void submit('start', opts)} busy={busy} />
            )}
          </>
        )}
        {!unknownResult &&
          job &&
          choice &&
          (!showVerification || (verifiedSite && stage && !expired)) && (
            <Approval
              job={job}
              choice={choice}
              busy={busy}
              accept={() => void submit(choice)}
              close={clear}
            />
          )}
      </section>
      {!unknownResult && showVerification && !verifiedSite && (
        <DomainTransfer
          key={refresh}
          stage={stage}
          onStage={onStage}
          onBusy={(value) => {
            setBusy(value);
            onBusy(value);
          }}
          verifyOnly={{
            site: job?.site,
            method: job?.proof_method,
            actionLabel: resumeRead ? action.resume : undefined,
            onVerified: async (site, id) => {
              setError(undefined);
              if (resumeRead) await submit('resume', undefined, id);
              else onVerified(site);
            },
            close: clear,
          }}
        />
      )}
      {job && <WordPressReport key={job.id} job={job} />}
    </div>
  );
}
