import { isObject } from './fieldValues';

export const operations = {
  layout: 'block',
  media: 'block',
  text: 'block',
  import: 'integration',
  sync: 'integration',
  preview: 'automation',
  publish: 'automation',
  translation: 'automation',
} as const;
export const operationCodes = Object.keys(operations) as (keyof typeof operations)[];

export type Source = 'synthetic' | 'control' | 'pilot';

export function validSiteCode(value: string) {
  return /^[a-z][a-z0-9-]{0,31}$/.test(value);
}

// Track library insertions by identity, without adding properties to published blocks.
// Moving and undo preserve identity. Duplication creates a new, unmarked object.
export class BuilderRun {
  private readonly reused = new WeakSet<object>();
  private readonly sessionId = crypto.randomUUID();
  private readonly started = performance.now();

  constructor(
    readonly site: string,
    readonly source: Source
  ) {}

  mark(block: unknown) {
    if (isObject(block)) this.reused.add(block);
  }

  edited(previous: object, next: object) {
    if (this.reused.has(previous)) this.reused.add(next);
  }

  elapsed() {
    return Math.max(1, Math.round(performance.now() - this.started));
  }

  finish(value: unknown) {
    const blocks = Array.isArray(value) ? value : [];
    return {
      schema: 'mdhaps.builder.v1',
      session_id: this.sessionId,
      site: this.site,
      source: this.source,
      elapsed_ms: this.elapsed(),
      blocks: blocks.length,
      reused_sections: blocks.filter((block) => this.reused.has(block)).length,
    };
  }
}

export type Measurement = ReturnType<BuilderRun['finish']>;

export function builderReport(measurement: Measurement, data: FormData) {
  const preview = data.get('preview');
  const failures = Number(data.get('failures'));
  const successes = Number(data.get('successes'));
  // Enumerate known operations, ignoring all other form fields.
  const costs = operationCodes.flatMap((code) =>
    data.has('cost-' + code)
      ? [
          {
            category: operations[code],
            code,
            count: Number(data.get('count-' + code)),
            total_ms: Number(data.get('seconds-' + code)) * 1000,
          },
        ]
      : []
  );
  return {
    ...measurement,
    preview_checks: Number(preview === 'match' || preview === 'mismatch'),
    preview_mismatches: Number(preview === 'mismatch'),
    import_attempts: successes + failures,
    import_failures: failures,
    costs,
  };
}
