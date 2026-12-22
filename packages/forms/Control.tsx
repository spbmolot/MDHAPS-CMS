import { useRef, useState } from 'react';

import { copy } from './copy';
import { localized, selectedOffer, type Locale, type Field } from './schema';

const allowedFileTypes = ['application/pdf', 'image/jpeg', 'image/png'];

export function fileIsAllowed(file: File) {
  return (
    file.size > 0 &&
    file.size <= 5 * 1024 * 1024 &&
    (file.type ? allowedFileTypes.includes(file.type) : /\.(pdf|jpe?g|png)$/i.test(file.name))
  );
}

type Props = {
  id: string;
  field: Field;
  locale: Locale;
  choice: string;
  onChoose: (value: string) => void;
  paired: boolean;
  error?: string;
};

function Attachment({ id, field, locale, error }: Props) {
  const labels = copy[locale];
  const ref = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File>();
  const invalid = !error && file && !fileIsAllowed(file);
  return (
    <div className="mf-file">
      <label className="mf-picker">
        <input
          ref={ref}
          type="file"
          id={id}
          name={id}
          required={field.required}
          data-testid={'public-field-' + field.key}
          aria-labelledby={id + '-title'}
          aria-describedby={id + '-help' + (error ? ' ' + id + '-error' : '')}
          aria-invalid={!!error || !!invalid}
          accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
          onChange={(event) => setFile(event.currentTarget.files?.[0])}
        />
        <svg
          viewBox="0 0 24 24"
          width="22"
          height="22"
          aria-hidden="true"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M20.5 11.5 12 20a6.4 6.4 0 0 1-9-9l8-8a4.5 4.5 0 0 1 6.4 6.4l-8.1 8a2.55 2.55 0 0 1-3.6-3.6L13 6.5" />
        </svg>
        <span>
          <bdi>{file?.name || labels.attach}</bdi>
          <span id={id + '-help'} className={invalid ? 'mf-error' : 'mf-hint'}>
            {invalid ? labels.invalidFile : labels.file}
          </span>
        </span>
      </label>
      {file && (
        <button
          type="button"
          className="mf-remove"
          onClick={() => {
            if (ref.current) ref.current.value = '';
            setFile(undefined);
            ref.current?.dispatchEvent(new Event('change', { bubbles: true }));
            ref.current?.focus();
          }}
          title={labels.remove}
          aria-label={labels.remove}
        >
          <svg
            width="18"
            height="18"
            viewBox="0 0 20 20"
            aria-hidden="true"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.7"
            strokeLinecap="round"
          >
            <path d="M4 4l12 12M16 4 4 16" />
          </svg>
        </button>
      )}
    </div>
  );
}

export function Control(props: Props) {
  const { id, field, locale, choice, onChoose, error } = props;
  const labels = copy[locale];
  const title = (
    <span id={id + '-title'}>
      <bdi>{localized(field.label, locale)}</bdi>
      {field.required && (
        <span className="mf-star" aria-hidden="true">
          {' '}
          *
        </span>
      )}
    </span>
  );
  const attrs = {
    id,
    name: id,
    'data-testid': 'public-field-' + field.key,
    required: field.required,
    'aria-invalid': !!error,
    'aria-describedby': error
      ? id + '-error'
      : field.type === 'service'
        ? id + '-offer'
        : undefined,
  };
  const type = field.type;
  const offer = selectedOffer(field, choice);
  return (
    <div className={props.paired ? 'mf-field' : 'mf-field mf-wide'}>
      {type === 'checkbox' ? (
        <label className="mf-check">
          <input
            {...attrs}
            type="checkbox"
            checked={choice === 'true'}
            onChange={(event) => onChoose(String(event.currentTarget.checked))}
          />
          {title}
        </label>
      ) : (
        <>
          <label htmlFor={id}>{title}</label>
          {type === 'file' ? (
            <Attachment {...props} />
          ) : type === 'textarea' ? (
            <textarea {...attrs} className="mf-input" dir="auto" rows={3} maxLength={5000} />
          ) : type === 'select' || type === 'service' || type === 'specialist' ? (
            <select
              {...attrs}
              className="mf-input"
              value={choice}
              onChange={(event) => onChoose(event.currentTarget.value)}
            >
              <option value="">{field.options.length ? labels.select : labels.empty}</option>
              {field.options.map((option) => (
                <option key={option.value} value={option.value}>
                  {localized(option.label, locale)}
                </option>
              ))}
            </select>
          ) : (
            <input
              {...attrs}
              className="mf-input"
              type={type}
              dir={type === 'text' ? 'auto' : 'ltr'}
              autoComplete={
                type === 'tel' || type === 'email'
                  ? type
                  : field.key === 'name'
                    ? 'name'
                    : undefined
              }
              maxLength={type === 'tel' ? 40 : type === 'email' ? 254 : 500}
            />
          )}
        </>
      )}
      {type === 'service' && !error && (
        <span
          id={id + '-offer'}
          className="mf-hint"
          role="status"
          data-testid={'public-offer-' + field.key}
        >
          {offer && (
            <>
              {offer.previous &&
                (offer.previous.duration !== offer.duration ||
                  offer.previous.title !== offer.title) && (
                  <span className="mf-previous">
                    {labels.previousOffer} · <bdi>{offer.previous.title}</bdi> ·{' '}
                    <bdi>{offer.previous.duration}</bdi>
                  </span>
                )}
              {labels.offerDuration} · <bdi>{offer.duration}</bdi>
            </>
          )}
        </span>
      )}
      {error && (
        <span id={id + '-error'} className="mf-error">
          {error}
        </span>
      )}
    </div>
  );
}
