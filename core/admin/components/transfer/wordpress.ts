import { useTools } from './client';
import { wordpressLabels } from './wordpressLabels';

export const jobsPath = 'transfer/wordpress/jobs';
export type WordPressJob = {
  id: string;
  site: string;
  wp_type: 'posts' | 'pages' | 'both';
  media: boolean;
  batch_size: number;
  phase: 'inventory' | 'apply' | 'recheck';
  status: 'running' | 'paused' | 'ready' | 'completed' | 'cancelled';
  generation: number;
  processed: number;
  total: number;
  requests: number;
  batches: number;
  counts: Record<string, number>;
  proof_valid: boolean;
  proof_method?: import('./DomainTransfer').Method;
  error?: string;
  updated_at: string;
  created_at: string;
};

export type JobAction = 'pause' | 'resume' | 'cancel' | 'apply' | 'recheck';

export function jobPath(job: WordPressJob) {
  if (!/^[0-9a-f]{32}$/.test(job.id)) throw new Error('invalid_job');
  return jobsPath + '/' + job.id;
}

export function needsProof(job: WordPressJob) {
  return (
    !job.proof_valid ||
    ['proof_expired', 'proof_failed', 'transfer_limit'].includes(job.error ?? '')
  );
}

export function actions(job: WordPressJob): JobAction[] {
  if (job.status === 'cancelled') return [];
  if (job.status === 'running') return ['pause', 'cancel'];
  if (job.status === 'paused' && job.error !== 'source_changed')
    return ['resume', 'recheck', 'cancel'];
  if (job.status === 'ready') return ['apply', 'recheck', 'cancel'];
  return ['recheck', 'cancel'];
}

export function useWordPress() {
  const tools = useTools();
  const { d, l, t, locale, errorMessage } = tools;
  const w = wordpressLabels[locale];
  const kind = { all: l.all, post: d.wpPosts, page: d.wpPages, image: w.image, link: w.link };
  const action = {
    pause: w.pause,
    resume: w.resume,
    cancel: w.cancel,
    recheck: w.compare,
    apply: w.save,
  };
  const names: Record<string, string> = {
    ...w,
    skipped: d.wpSkipped,
    unchanged: l.clean,
    theme: l.theme,
    schema: l.schema,
    invalid: l.invalid,
    reserved: l.reserved,
    duplicate: l.duplicate,
    transfer_limit: d.limited,
    invalid_media: d.invalidMedia,
  };
  function describe(code: string) {
    return Object.prototype.hasOwnProperty.call(names, code) ? names[code] : code;
  }

  function explain(error: unknown) {
    const code = error instanceof Error ? error.message : error;
    switch (code) {
      case 'job_missing':
        return w.missingJob;
      case 'invalid_job':
        return w.reload;
      case 'proof_expired':
        return w.renew;
      case 'site_mismatch':
        return w.mismatch;
      case 'job_busy':
        return w.busy;
      case 'permissions_changed':
        return t('access.denied');
      case 'source_changed':
        return l.sourceChanged;
      case 'media_error':
        return d.invalidMedia;
      case 'interrupted':
        return w.interrupted;
      case 'too_large':
      case 'too_many':
        return d.limited;
      case 'invalid_export':
        return d.unavailable;
      default: {
        const text = errorMessage(typeof error === 'string' ? new Error(error) : error);
        return text === t('access.failed') ? w.reload : text;
      }
    }
  }

  return { ...tools, w, action, kind, describe, explain };
}
