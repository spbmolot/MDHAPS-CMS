import Link from 'next/link';
import { ChevronDown, Timer as TimerIcon } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import {
  BuilderRun,
  builderReport,
  operationCodes,
  type Measurement,
  validSiteCode,
  type Source,
} from '@/lib/builderPilot';
import { useI18n } from '@/lib/i18n';
import { builderPilotLabels } from '@/lib/i18n/builderPilot';
import {
  btnPrimary,
  btnSecondary,
  btnSmSecondary,
  cardClass,
  checkboxClass,
  helpTextClass,
  inputSmClass,
  pageTitleClass,
} from './ui';

function useLabels() {
  return builderPilotLabels(useI18n().locale);
}

function Timer({ run }: { run: BuilderRun }) {
  const [seconds, setSeconds] = useState(0);
  const labels = useLabels();
  useEffect(() => {
    const timer = setInterval(() => setSeconds(Math.floor(run.elapsed() / 1000)), 1000);
    return () => clearInterval(timer);
  }, [run]);
  return (
    <span className="tabular-nums" role="timer">
      {run.site} · {labels[run.source]} · {seconds} {labels.seconds}
    </span>
  );
}

export function BuilderPilot({
  run,
  onChange,
  touched,
  busy,
}: {
  run?: BuilderRun;
  onChange: (run?: BuilderRun) => void;
  touched: boolean;
  busy: boolean;
}) {
  const labels = useLabels();
  const [site, setSite] = useState('journal');
  const [code, setCode] = useState('');
  const selected = site || code;
  const [source, setSource] = useState<Source>('synthetic');
  if (run)
    return (
      <div
        className={
          cardClass + ' mb-4 flex flex-wrap items-center justify-between gap-3 p-4 text-sm'
        }
      >
        <Timer run={run} />
        <button type="button" className={btnSmSecondary} disabled={busy} onClick={() => onChange()}>
          {labels.stop}
        </button>
      </div>
    );
  return (
    <details
      data-testid="builder-pilot"
      className="group mb-5 rounded-xl border border-primary/20 bg-primary/[.04] px-4 py-3 text-sm"
    >
      <summary className="flex cursor-pointer list-none items-center gap-2 font-medium text-foreground [&::-webkit-details-marker]:hidden">
        <TimerIcon aria-hidden size={17} className="shrink-0 text-primary" />
        {labels.title}
        <ChevronDown
          aria-hidden
          size={16}
          className="ms-auto shrink-0 text-muted transition-transform group-open:rotate-180"
        />
      </summary>
      {touched || !globalThis.crypto?.randomUUID ? (
        <p className={helpTextClass}>{touched ? labels.late : labels.unavailable}</p>
      ) : (
        <>
          <p className={helpTextClass}>{labels.privacy}</p>
          <div className="mt-3 flex flex-wrap items-end gap-3 [&>label]:min-w-0 [&>label]:max-w-full [&>label>select]:mt-1">
            <label>
              {labels.site}
              <select
                className={inputSmClass}
                value={site}
                onChange={(e) => setSite(e.target.value)}
              >
                <option value="journal">Journal</option>
                <option value="studio">Studio</option>
                <option value="">{labels.other}</option>
              </select>
            </label>
            {!site && (
              <label>
                {labels.code}
                <input
                  value={code}
                  maxLength={32}
                  autoComplete="off"
                  placeholder="desk-3"
                  aria-describedby="pilot-code-help"
                  aria-invalid={!!code && !validSiteCode(code)}
                  className={inputSmClass}
                  onChange={(e) => setCode(e.target.value)}
                />
              </label>
            )}
            <label>
              {labels.source}
              <select
                className={inputSmClass}
                value={source}
                onChange={(e) => setSource(e.target.value as Source)}
              >
                <option value="synthetic">{labels.synthetic}</option>
                <option value="control">{labels.control}</option>
                <option value="pilot">{labels.pilot}</option>
              </select>
            </label>
            <button
              type="button"
              className={btnPrimary}
              disabled={busy || !validSiteCode(selected)}
              onClick={() => onChange(new BuilderRun(selected, source))}
            >
              {labels.start}
            </button>
          </div>
          {!site && (
            <p id="pilot-code-help" className={helpTextClass}>
              {labels.codeHelp}
            </p>
          )}
        </>
      )}
    </details>
  );
}

function CostRow({ code }: { code: (typeof operationCodes)[number] }) {
  const labels = useLabels();
  const [active, setActive] = useState(false);
  return (
    <fieldset className="flex flex-wrap items-center gap-3 py-2">
      <label className="flex min-w-52 items-center gap-2">
        <input
          type="checkbox"
          name={'cost-' + code}
          className={checkboxClass}
          checked={active}
          onChange={(e) => setActive(e.target.checked)}
        />
        {labels[code]}
      </label>
      {active && (
        <>
          <label className="w-28">
            {labels.count}
            <input
              type="number"
              name={'count-' + code}
              required
              min={2}
              max={1000}
              className={inputSmClass}
            />
          </label>
          <label className="w-32">
            {labels.total}
            <input
              type="number"
              name={'seconds-' + code}
              required
              min={1}
              max={86400}
              className={inputSmClass}
            />
          </label>
        </>
      )}
    </fieldset>
  );
}

export function BuilderResults({ measurement, slug }: { measurement: Measurement; slug: string }) {
  const labels = useLabels();
  const [successes, setSuccesses] = useState(0);
  const [failures, setFailures] = useState(0);
  function download(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const report = builderReport(measurement, new FormData(event.currentTarget));
    const link = document.createElement('a');
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' })
    );
    link.download = 'builder-' + report.site + '-' + report.session_id + '.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  return (
    <div className="max-w-3xl space-y-4">
      <h1 className={pageTitleClass}>{labels.saved}</h1>
      <p className="text-sm font-medium">
        {measurement.site} · {labels[measurement.source]} ·{' '}
        {(measurement.elapsed_ms / 1000).toFixed(1)} {labels.seconds} · {labels.blocks}{' '}
        {measurement.blocks} · {labels.reused} {measurement.reused_sections}
      </p>
      <Link
        className={btnSecondary}
        prefetch={false}
        href={'/content/edit?type=page&slug=' + encodeURIComponent(slug)}
        target="_blank"
        rel="noopener noreferrer"
      >
        {labels.open}
      </Link>
      {measurement.elapsed_ms > 86400000 ? (
        <p role="alert">{labels.expired}</p>
      ) : (
        <form
          onSubmit={download}
          data-testid="builder-results"
          className={cardClass + ' space-y-4 p-5 text-sm'}
        >
          <p className={helpTextClass}>{labels.compare}</p>
          <label className="block">
            {labels.comparison}
            <select name="preview" className={inputSmClass}>
              <option value="unchecked">{labels.unchecked}</option>
              <option value="match">{labels.match}</option>
              <option value="mismatch">{labels.mismatch}</option>
            </select>
          </label>
          <p className={helpTextClass}>{labels.imports}</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <label>
              {labels.successes}
              <input
                name="successes"
                type="number"
                min={0}
                max={1000 - failures}
                defaultValue={0}
                required
                onChange={(e) => setSuccesses(Number(e.target.value))}
                className={inputSmClass}
              />
            </label>
            <label>
              {labels.failures}
              <input
                name="failures"
                type="number"
                min={0}
                max={1000 - successes}
                defaultValue={0}
                required
                onChange={(e) => setFailures(Number(e.target.value))}
                className={inputSmClass}
              />
            </label>
          </div>
          <details>
            <summary className="cursor-pointer font-medium">{labels.costs}</summary>
            <p className={helpTextClass}>{labels.costHelp}</p>
            {operationCodes.map((code) => (
              <CostRow key={code} code={code} />
            ))}
          </details>
          <p className={helpTextClass}>{labels.leave}</p>
          <button type="submit" className={btnPrimary}>
            {labels.download}
          </button>
        </form>
      )}
      <Link className={btnSecondary} href="/content?type=page">
        {labels.back}
      </Link>
    </div>
  );
}
