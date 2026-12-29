'use client';

import { useEffect, useRef, useState } from 'react';
import { useI18n, type LocaleCode } from '@/lib/i18n';
import { btnPrimary, btnSecondary, cardClass } from '@/components/ui';
import { diffLabels } from './DiffLabels';

export type NumberCheck = {
  locale: string;
  field: string;
  before: unknown;
  after: unknown;
  translation: string | number;
  numbers: { id: string; value: string }[];
};

const en = {
  title: 'Check numbers in translations',
  help: 'The source has changed. Edit the translation or confirm each number you want to keep.',
  keep: 'Keep',
  expired: 'Reopen the draft and send it for review again to check the translated numbers.',
};

export const numberReviewLabels = {
  en,
  ru: {
    title: 'Проверка чисел в переводах',
    help: 'Оригинал изменился. Исправьте перевод или отметьте каждое число, которое хотите оставить.',
    keep: 'Оставить',
    expired:
      'Верните редакцию в работу и снова отправьте на проверку, чтобы сверить числа в переводах.',
  },
  de: {
    title: 'Zahlen in Übersetzungen prüfen',
    help: 'Der Ausgangstext hat sich geändert. Korrigieren Sie die Übersetzung oder bestätigen Sie jede Zahl, die Sie beibehalten möchten.',
    keep: 'Beibehalten',
    expired:
      'Öffnen Sie den Entwurf erneut und reichen Sie ihn zur Prüfung der übersetzten Zahlen ein.',
  },
  fr: {
    title: 'Vérifier les nombres dans les traductions',
    help: 'Le texte source a changé. Modifiez la traduction ou confirmez chaque nombre à conserver.',
    keep: 'Conserver',
    expired:
      'Rouvrez le brouillon et soumettez-le de nouveau pour vérifier les nombres dans les traductions.',
  },
  es: {
    title: 'Revisar las cifras de las traducciones',
    help: 'El original ha cambiado. Corrige la traducción o confirma cada cifra que quieras mantener.',
    keep: 'Mantener',
    expired:
      'Vuelve a abrir el borrador y envíalo de nuevo a revisión para comprobar las cifras traducidas.',
  },
  pt: {
    title: 'Verificar os números nas traduções',
    help: 'O original mudou. Edite a tradução ou confirme cada número que deseja manter.',
    keep: 'Manter',
    expired: 'Reabra o rascunho e envie-o de novo para revisão dos números nas traduções.',
  },
  ar: {
    title: 'مراجعة الأرقام في الترجمات',
    help: 'تغيّر النص الأصلي. عدّل الترجمة أو أكّد كل رقم تريد الاحتفاظ به.',
    keep: 'الاحتفاظ بالرقم',
    expired: 'أعد فتح المسودة وأرسلها للمراجعة من جديد للتحقق من الأرقام في الترجمات.',
  },
  hi: {
    title: 'अनुवादों में संख्याएँ जाँचें',
    help: 'मूल पाठ बदल गया है। अनुवाद सुधारें या जिस संख्या को रखना चाहते हैं उसकी अलग से पुष्टि करें।',
    keep: 'बनाए रखें',
    expired:
      'अनुवादों की संख्याएँ जाँचने के लिए मसौदे को फिर से खोलें और समीक्षा के लिए दोबारा भेजें।',
  },
  ja: {
    title: '翻訳の数値を確認',
    help: '原文が変更されました。翻訳を修正するか、そのまま残す数値を一つずつ確認してください。',
    keep: 'そのまま残す',
    expired: '下書きを開き直し、再度レビューを依頼して翻訳の数値を確認してください。',
  },
  zh: {
    title: '核对译文中的数字',
    help: '原文已更改。请修改译文，或逐一确认要保留的数字。',
    keep: '保留',
    expired: '请重新打开草稿并再次提交审核，以核对译文中的数字。',
  },
} satisfies Record<LocaleCode, typeof en>;

function asText(value: unknown) {
  return typeof value === 'string'
    ? value.replace(/<\/?[a-zA-Z][^<>]*>/g, ' ')
    : JSON.stringify(value ?? null);
}

export function NumberReview({
  checks,
  languages,
  onCancel,
  onEdit,
  onSubmit,
}: {
  checks: NumberCheck[];
  languages: Record<string, { name: string }>;
  onCancel: () => void;
  onEdit: (code: string) => void;
  onSubmit: (ids: string[]) => void;
}) {
  const { t, locale } = useI18n();
  const labels = numberReviewLabels[locale];
  const diff = diffLabels[locale];
  const dialog = useRef<HTMLDialogElement>(null);
  const [checked, setChecked] = useState(() => new Set<string>());
  const total = checks.reduce((n, check) => n + check.numbers.length, 0);

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      aria-labelledby="number-review-title"
      aria-describedby="number-review-help"
      onCancel={onCancel}
      className={
        cardClass +
        ' m-auto w-[min(44rem,96vw)] max-h-[92dvh] p-0 text-foreground backdrop:bg-black/50'
      }
    >
      <div className="flex max-h-[90dvh] flex-col">
        <header className="space-y-1 border-b border-border p-4">
          <h2 id="number-review-title" className="text-lg font-semibold">
            {labels.title}
          </h2>
          <p id="number-review-help" className="text-sm text-muted">
            {labels.help}
          </p>
        </header>
        <div className="min-h-0 space-y-4 overflow-y-auto p-4">
          {checks.map(({ locale: code, field, before, after, translation, numbers }) => (
            <section
              key={numbers[0].id}
              className="space-y-3 rounded-xl border border-border p-3 text-sm"
            >
              <header className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="min-w-0 break-all font-semibold">
                  <bdi>{languages[code]?.name || code}</bdi> · <bdi dir="ltr">{field}</bdi>
                </h3>
                <button type="button" className={btnSecondary} onClick={() => onEdit(code)}>
                  {t('common.edit')} · <bdi>{code}</bdi>
                </button>
              </header>
              <dl className="space-y-2">
                {[
                  [diff.before, before],
                  [diff.after, after],
                  [diff.translation, translation],
                ].map(([label, text]) => (
                  <div key={String(label)}>
                    <dt className="text-xs text-muted">{String(label)}</dt>
                    <dd
                      dir="auto"
                      className="max-h-40 overflow-auto whitespace-pre-wrap break-words"
                    >
                      {asText(text)}
                    </dd>
                  </div>
                ))}
              </dl>
              <div className="flex flex-wrap gap-2">
                {numbers.map(({ id, value }) => (
                  <label
                    key={id}
                    className="flex min-w-0 cursor-pointer items-center gap-2 rounded-lg bg-primary/5 px-3 py-2 font-medium"
                  >
                    <input
                      type="checkbox"
                      checked={checked.has(id)}
                      onChange={(event) => {
                        const selected = event.currentTarget.checked;
                        setChecked((previous) => {
                          const next = new Set(previous);
                          if (selected) next.add(id);
                          else next.delete(id);
                          return next;
                        });
                      }}
                    />
                    <span className="break-all">
                      {labels.keep} <bdi>{value}</bdi>
                    </span>
                    <span className="sr-only">
                      {code} · {field}
                    </span>
                  </label>
                ))}
              </div>
            </section>
          ))}
        </div>
        <footer className="flex flex-wrap items-center justify-end gap-3 border-t border-border p-4">
          <span className="me-auto text-sm tabular-nums" aria-live="polite">
            {checked.size} / {total}
          </span>
          <button type="button" className={btnSecondary} onClick={onCancel}>
            {t('common.cancel')}
          </button>
          <button
            type="button"
            className={btnPrimary}
            disabled={!total || checked.size !== total}
            onClick={() => onSubmit(Array.from(checked))}
          >
            {t('editorial.submit')}
          </button>
        </footer>
      </div>
    </dialog>
  );
}
