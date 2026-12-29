import type { LocaleCode } from '@/lib/i18n';
import { localized } from '@/components/forms/types';
import { relationLabels } from '@/components/relationLabels';
import { labels } from './labels';
import type { Impact } from './shared';

export type Effects = {
  translations: { locale: string; status: string }[];
  forms: { slug: string; title: Record<string, string>; blocked: boolean }[];
  forms_total: number;
  blocked_total: number;
};

// Include sufficient context to distinguish identically named targets.
// Never allow a multi-line title to hide the final warning in a native dialog.
function short(value: string) {
  return value.replace(/\s+/g, ' ').slice(0, 70);
}

export function deletionSummary(result: Impact, locale: LocaleCode) {
  const t = labels[locale];
  const l = relationLabels[locale];
  const data = result.deletion;
  const names = result.affected.slice(0, 6).map((item) => {
    const info = [
      item.type + '/' + item.slug,
      item.locales?.join(', '),
      item.working_copy ? t.revision : '',
    ].filter(Boolean);
    return '• ' + short(item.title) + ' · ' + info.join(' · ');
  });
  const total = result.affected_total ?? names.length;
  const sections = [];
  if (total > 0) {
    sections.push(
      [t.affected + ' · ' + total.toLocaleString(locale), ...names, total > names.length ? '…' : '']
        .filter(Boolean)
        .join('\n')
    );
  }
  if (data?.translations.length) {
    sections.push(l.translations + ' · ' + data.translations.map((tr) => tr.locale).join(', '));
  }
  if (data?.forms_total) {
    const forms = data.forms
      .slice(0, 6)
      .map((item) => '• ' + short(localized(item.title, locale)) + ' · ' + item.slug);
    if (data.forms_total > forms.length) forms.push('…');
    sections.push([l.forms + ' · ' + data.forms_total.toLocaleString(locale), ...forms].join('\n'));
    if (data.blocked_total)
      sections.push(l.blocked + ' · ' + data.blocked_total.toLocaleString(locale));
  }
  return sections.join('\n\n');
}

export function DeletionDetails({ effects, locale }: { effects: Effects; locale: LocaleCode }) {
  const l = relationLabels[locale];
  if (!effects.translations.length && !effects.forms_total) return null;
  return (
    <div
      className="space-y-3 border-t border-border px-5 py-4 text-sm [overflow-wrap:anywhere]"
      data-testid="delete-effects"
    >
      {!!effects.translations.length && (
        <p>
          <span className="font-semibold">{l.translations}</span> ·{' '}
          <bdi>{effects.translations.map((item) => item.locale).join(', ')}</bdi>
        </p>
      )}
      {!!effects.forms_total && (
        <div>
          <p className="font-semibold">
            {l.forms} · {effects.forms_total.toLocaleString(locale)}
          </p>
          {!!effects.blocked_total && (
            <p className="text-danger">
              {l.blocked} · {effects.blocked_total.toLocaleString(locale)}
            </p>
          )}
          <ul className="mt-2 space-y-1">
            {effects.forms.map((item) => (
              <li key={item.slug} className={item.blocked ? 'text-danger' : 'text-muted'}>
                <bdi>{localized(item.title, locale)}</bdi> · <bdi dir="ltr">{item.slug}</bdi>
                {item.blocked && (
                  <span className="ms-1 font-bold" aria-hidden>
                    !
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
