'use client';

import { useState } from 'react';
import type { FieldDefinition } from '@/lib/contentTypes';
import type { FieldValues } from '@/lib/fieldValues';
import {
  blockLinks,
  changeLink,
  describeBlock,
  linkedDraft,
  newBlockId,
} from '@/lib/blockIdentity';
import { useI18n } from '@/lib/i18n';
import { inputSmClass } from '@/components/ui';
import { blockLabels } from './BlockLabels';

/** Explicit links can be changed even when all legacy matches were inferred.
 * Unlinked rows are always visible when opening an ambiguous translation. */
export default function BlockLinks({
  fields,
  original,
  values,
  onChange,
}: {
  fields: FieldDefinition[];
  original: FieldValues;
  values: FieldValues;
  onChange: (name: string, value: unknown, path: string) => void;
}) {
  const { locale } = useI18n();
  const l = blockLabels[locale];
  const { source, translated, links, reserved } = blockLinks(fields, original, values);
  const unresolved = translated.filter((row) => !row.id && !links.get(row.path)?.id).length;
  const [expanded, setExpanded] = useState<boolean>();
  if (!translated.length) return null;
  const open = expanded ?? unresolved > 0;
  const choices = open ? source.map((row) => ({ ...row, description: describeBlock(row) })) : [];
  return (
    <section
      data-testid="block-links"
      className="min-w-0 rounded-xl border border-border p-3 text-sm"
    >
      <button
        type="button"
        aria-expanded={open}
        className="flex w-full flex-wrap justify-between gap-1 text-start font-semibold text-primary"
        onClick={() => setExpanded(!open)}
      >
        <span>
          {open ? '−' : '+'} {l.title}
        </span>
        {!!unresolved && (
          <span className="text-warning">
            {l.pending} · {unresolved}
          </span>
        )}
      </button>
      {open && (
        <div className="mt-3 max-h-96 space-y-3 overflow-y-auto pe-1">
          {source.some((row) => !row.id) && (
            <p className="text-warning" data-testid="block-legacy">
              {l.legacy}
            </p>
          )}
          {translated.map((row) => {
            const linked = links.get(row.path);
            const current = linked?.id ?? (row.id ? 'local' : '');
            const options = choices.filter((candidate) => candidate.item.type === row.item.type);
            return (
              <label
                key={row.path}
                className="grid min-w-0 items-center gap-1.5 border-t border-border pt-2 md:grid-cols-2"
              >
                <bdi className="min-w-0 break-words">{describeBlock(row)}</bdi>
                <select
                  data-testid={'block-link-' + row.path}
                  className={inputSmClass + ' min-w-0 max-w-full'}
                  value={current}
                  dir="auto"
                  onChange={(event) => {
                    const id = event.target.value === 'local' ? newBlockId() : event.target.value;
                    const name = row.path.split('.')[0];
                    const next = linkedDraft(
                      fields,
                      original,
                      changeLink(fields, values, row.path, id)
                    );
                    setExpanded(true);
                    onChange(name, next[name], row.path);
                  }}
                >
                  {!current && (
                    <option disabled value="">
                      {l.choose}
                    </option>
                  )}
                  <option value="local">{l.local}</option>
                  {options.map((candidate) => {
                    const used =
                      !!candidate.id && reserved.has(candidate.id) && candidate.id !== current;
                    return (
                      <option
                        key={candidate.path}
                        value={candidate.id ?? candidate.path}
                        disabled={!candidate.id || used}
                      >
                        {candidate.description}
                        {used ? ' · ' + l.assigned : ''}
                      </option>
                    );
                  })}
                </select>
              </label>
            );
          })}
        </div>
      )}
    </section>
  );
}
