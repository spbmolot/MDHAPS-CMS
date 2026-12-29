'use client';

import { useEffect, useId, useRef, useState, type FormEvent } from 'react';

import { readOptions } from './Catalog';
import { Control, fileIsAllowed } from './Control';
import { analyticsHeaders, recordFocus } from './analytics';
import { catalogCopy } from './catalogCopy';
import { copy } from './copy';
import {
  choose,
  initialChoices,
  localized,
  missingChoices,
  selectedOffer,
  visibleFields,
  type Locale,
  type Field,
  type Option,
  type Definition,
  type Prefill,
} from './schema';

type Props = { form: Definition; locale: Locale; prefill?: Prefill };
type Challenge = { token: string } | { error: 'slowDown' | 'unavailable' | 'changed' | 'expired' };

function withOptions(field: Field, options?: Option[]): Field {
  if (!options?.length) return field;
  const values = new Set(options.map((item) => item.value));
  return {
    ...field,
    options: [...options, ...field.options.filter((item) => !values.has(item.value))],
  };
}

export function PublicForm({ form, locale, prefill = {} }: Props) {
  const labels = copy[locale];
  const endpoint = '/api/public/forms/' + encodeURIComponent(form.slug);
  const id = useId();
  const [choices, setChoices] = useState(() => initialChoices(form.fields, prefill));
  const [picked, setPicked] = useState<Record<string, Option[]>>({});
  const [refresh, setRefresh] = useState<Record<string, number>>({});
  const suggestion = useRef<AbortController | undefined>(undefined);
  const [suggesting, setSuggesting] = useState(false);
  useEffect(() => () => suggestion.current?.abort(), []);
  const definition = form.fields.map((field) => withOptions(field, picked[field.key]));
  const fields = visibleFields(definition, choices);
  const blocked = fields.find(missingChoices);
  const unavailable = form.fields.some((field) => !field.condition && missingChoices(field));
  const paired = new Set<string>();
  let unpaired: string | undefined;
  for (const field of fields) {
    if (['file', 'textarea', 'checkbox'].includes(field.type)) unpaired = undefined;
    else if (unpaired) {
      paired.add(unpaired);
      paired.add(field.key);
      unpaired = undefined;
    } else unpaired = field.key;
  }
  const [attempt, setAttempt] = useState(0);
  const [challenge, setChallenge] = useState<Challenge>();
  const [sent, setSent] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<{ text: string; id?: string }>();
  const notice = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (unavailable) return;
    // Next link prefetch and server renders must never count as views.
    // Defer one tick so Strict Mode can cancel its first mount as well.
    const ctrl = new AbortController();
    const start = async () => {
      try {
        const response = await fetch(endpoint + '/view', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', ...analyticsHeaders(true) },
          referrerPolicy: 'no-referrer',
          body: JSON.stringify({ locale, version: form.version }),
          credentials: 'omit',
          cache: 'no-store',
          redirect: 'error',
          signal: ctrl.signal,
        });
        if (!response.ok) {
          setChallenge({
            error:
              response.status === 409
                ? 'changed'
                : response.status === 429
                  ? 'slowDown'
                  : 'unavailable',
          });
          return;
        }
        const data = await response.json();
        if (typeof data?.token !== 'string' || !data.token) throw new Error();
        if (!ctrl.signal.aborted) setChallenge({ token: data.token });
      } catch {
        if (!ctrl.signal.aborted) setChallenge({ error: 'unavailable' });
      }
    };
    const timer = setTimeout(start, 0);
    return () => {
      ctrl.abort();
      clearTimeout(timer);
    };
  }, [endpoint, locale, form.version, attempt, unavailable]);

  useEffect(() => {
    if (error?.id) document.getElementById(error.id)?.focus();
    else if (sent || error || (challenge && 'error' in challenge)) notice.current?.focus();
  }, [error, sent, challenge]);

  function remember(key: string, option: Option) {
    // Keep outstanding comparisons even if the visitor briefly chooses another item.
    setPicked((prev) => ({
      ...prev,
      [key]: [
        option,
        ...(prev[key] || []).filter((item) => item.offer?.previous && item.value !== option.value),
      ],
    }));
  }

  async function select(field: Field, value: string, option?: Option) {
    const next = choose(definition, choices, option ? withOptions(field, [option]) : field, value);
    if (option) remember(field.key, option);
    setError(undefined);
    const specialist = visibleFields(definition, next).find((item) => item.type === 'specialist');
    if (field.type === 'service' || field.type === 'specialist' || !specialist) {
      suggestion.current?.abort();
      setSuggesting(false);
    }
    const slug = option?.specialist;
    if (
      !specialist ||
      field.type !== 'service' ||
      !slug ||
      specialist.options.some((item) => item.value === slug)
    ) {
      setChoices(next);
      return;
    }
    // The suggested specialist may be on a different page. Never override a
    // manual choice or a newer service selection when a slow request finishes.
    setChoices({ ...next, [specialist.key]: '' });
    const ctrl = new AbortController();
    suggestion.current = ctrl;
    setSuggesting(true);
    try {
      const page = await readOptions(
        { endpoint, locale, version: form.version },
        'specialist',
        ctrl.signal,
        { selected: slug }
      );
      const selected = page.options.find((item) => item.value === slug);
      if (ctrl.signal.aborted || !selected) return;
      remember(specialist.key, selected);
      setChoices((prev) => ({ ...prev, [specialist.key]: selected.value }));
    } catch {
      if (!ctrl.signal.aborted)
        setError({ id: id + '-' + specialist.key, text: catalogCopy[locale].searchFailed });
    } finally {
      if (!ctrl.signal.aborted) setSuggesting(false);
    }
  }

  function revise(field: Field, option?: Option) {
    const key = field.key;
    if (option?.value === choices[key] && option?.offer?.token && option.offer.previous?.token) {
      remember(key, option);
      setError({ id: id + '-' + key + '-confirm', text: catalogCopy[locale].changed });
      return;
    }
    setChoices((prev) => ({ ...prev, [key]: '' }));
    setPicked((prev) => {
      const next = { ...prev };
      delete next[key];
      return next;
    });
    setRefresh((prev) => ({ ...prev, [key]: (prev[key] || 0) + 1 }));
    setError({ id: id + '-' + key, text: catalogCopy[locale].selectAgain });
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (blocked || suggesting || sending || sent || !challenge || !('token' in challenge)) return;
    const inputs = new FormData(event.currentTarget);
    const body = new FormData();
    const values: Record<string, string> = {};
    const offers: Record<string, { current: string; previous?: string; confirmed?: true }> = {};
    for (const field of fields) {
      const key = id + '-' + field.key;
      const raw = inputs.get(key);
      if (field.type === 'file') {
        if (raw instanceof File && raw.name) {
          if (!fileIsAllowed(raw)) return setError({ id: key, text: labels.invalidFile });
          body.set('file_' + field.key, raw);
        } else if (field.required) return setError({ id: key, text: labels.missing });
        continue;
      }
      const value = field.type === 'checkbox' ? String(raw !== null) : String(raw ?? '').trim();
      if (field.required && (!value || (field.type === 'checkbox' && value !== 'true')))
        return setError({ id: key, text: labels.missing });
      if (!value) continue;
      if (field.type === 'email' && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value))
        return setError({ id: key, text: labels.email });
      if (
        field.type === 'tel' &&
        (!/^[0-9 ()+.-]{6,40}$/.test(value) || value.replace(/\D/g, '').length < 6)
      )
        return setError({ id: key, text: labels.phone });
      values[field.key] = value;
      const offer = selectedOffer(field, value);
      if (offer?.previous && !inputs.has(key + '-confirm'))
        return setError({ id: key + '-confirm', text: catalogCopy[locale].changed });
      if (offer)
        offers[field.key] = {
          current: offer.token,
          previous: offer.previous?.token,
          confirmed: offer.previous ? true : undefined,
        };
    }
    if (!inputs.has('consent'))
      return setError({ id: id + '-consent-check', text: labels.needsConsent });
    body.set(
      'payload',
      JSON.stringify({
        locale,
        version: form.version,
        catalog_version: 2,
        token: challenge.token,
        consent: true,
        website: inputs.get('website') ?? '',
        values,
        ...(Object.keys(offers).length ? { offers } : {}),
      })
    );
    setSending(true);
    setError(undefined);
    try {
      const response = await fetch(endpoint + '/submit', {
        method: 'POST',
        headers: analyticsHeaders(),
        referrerPolicy: 'no-referrer',
        credentials: 'omit',
        cache: 'no-store',
        redirect: 'error',
        body,
      });
      if (response.ok) {
        setSent(true);
        return;
      }
      const reason = await response.json().catch(() => null);
      const detail =
        reason?.detail?.detail ??
        reason?.detail ??
        reason?.error?.detail ??
        reason?.error ??
        reason;
      const changedField = fields.find(
        (field) =>
          field.key === detail?.field && (field.type === 'service' || field.type === 'specialist')
      );
      if (changedField && response.status === 409 && detail.code === 'offer_changed') {
        revise(changedField, detail.option);
      } else if (changedField && response.status === 422) {
        revise(changedField);
      } else if (response.status === 409) {
        setChallenge({ error: detail?.code === 'token_expired' ? 'expired' : 'changed' });
      } else if (response.status === 422 && fields.some((field) => field.key === detail?.field)) {
        setError({ id: id + '-' + detail.field, text: labels.invalid });
      } else {
        const text =
          response.status === 429
            ? labels.slowDown
            : response.status === 413
              ? labels.invalidFile
              : response.status === 422
                ? labels.review
                : labels.failed;
        setError({ text });
      }
    } catch {
      setError({ text: labels.failed });
    } finally {
      setSending(false);
    }
  }

  if (sent)
    return (
      <div
        ref={notice}
        className="mf-panel mf-success"
        tabIndex={-1}
        role="status"
        data-testid="public-success"
      >
        <svg
          width="48"
          height="48"
          viewBox="0 0 48 48"
          aria-hidden="true"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.3"
        >
          <circle cx="24" cy="24" r="22" />
          <path d="m13 24 8 8 15-17" />
        </svg>
        <strong>{labels.success}</strong>
      </div>
    );
  const unavailableNotice = blocked && (
    <div className="mf-unavailable" role="status" data-testid="public-catalog-empty">
      <strong>{labels.noChoices}</strong>
      <div>
        <bdi>{localized(blocked.label, locale)}</bdi> · {labels.empty}
      </div>
      {form.canContact && <a href={'/' + locale + '/forms/contact'}>{labels.contact}</a>}
      <button className="mf-action" type="button" onClick={() => location.reload()}>
        {labels.reload}
      </button>
    </div>
  );
  if (unavailable) return <div className="mf-panel">{unavailableNotice}</div>;
  const consent = id + '-consent-check';
  const problem = challenge && 'error' in challenge ? challenge.error : null;
  return (
    <form
      method="post"
      encType="multipart/form-data"
      noValidate
      className="mf-panel"
      aria-label={localized(form.title, locale)}
      onSubmit={submit}
      onChange={(event) => {
        if (error && (!error.id || (event.target as HTMLElement).id === error.id))
          setError(undefined);
      }}
      data-testid="public-form"
    >
      {unavailableNotice}
      <fieldset
        disabled={sending || !challenge}
        className="mf-fields"
        onFocus={(event) => {
          if (
            !event.isTrusted ||
            !challenge ||
            !('token' in challenge) ||
            error?.id === event.target.id
          )
            return;
          const field = fields.find((item) =>
            [id + '-' + item.key, id + '-' + item.key + '-search'].includes(event.target.id)
          );
          if (field) recordFocus(endpoint, challenge.token, field.key);
        }}
      >
        <input
          name="website"
          type="text"
          tabIndex={-1}
          aria-hidden="true"
          className="mf-trap"
          autoComplete="off"
        />
        {fields.map((field) => {
          const key = id + '-' + field.key;
          return (
            <Control
              key={field.key}
              id={key}
              paired={paired.has(field.key)}
              field={field}
              initial={form.fields.find((item) => item.key === field.key)!}
              catalog={{ endpoint, version: form.version, locale }}
              refresh={refresh[field.key] || 0}
              locale={locale}
              choice={Object.hasOwn(choices, field.key) ? choices[field.key] : ''}
              error={error?.id === key ? error.text : undefined}
              onChoose={(value, option) => {
                void select(field, value, option);
              }}
            />
          );
        })}
      </fieldset>
      {!blocked && (
        <div className="mf-footer">
          <span className="mf-hint">
            <span className="mf-star">*</span> {labels.required}
          </span>
          <label className="mf-check">
            <input
              id={consent}
              type="checkbox"
              name="consent"
              required
              data-testid="public-consent"
              aria-invalid={error?.id === consent}
              aria-describedby={error?.id === consent ? id + '-error' : undefined}
              disabled={sending || !challenge}
            />
            <span>
              {labels.consent}
              <span className="mf-star" aria-hidden="true">
                {' '}
                *
              </span>
            </span>
          </label>
          {(problem || error) && (
            <div
              ref={notice}
              id={id + '-error'}
              tabIndex={-1}
              className="mf-error"
              data-testid="public-error"
              role="alert"
            >
              {problem
                ? labels[problem]
                : error?.id && error.id !== consent
                  ? labels.review
                  : error?.text}
            </div>
          )}
          <noscript>{labels.unavailable}</noscript>
          {problem ? (
            <button
              className="mf-action"
              type="button"
              onClick={() => {
                if (problem === 'changed') location.reload();
                else {
                  setChallenge(undefined);
                  setAttempt((value) => value + 1);
                }
              }}
            >
              {problem === 'changed' ? labels.reload : labels.retry}
            </button>
          ) : (
            <button
              type="submit"
              className="mf-action"
              disabled={sending || !challenge || suggesting}
              data-testid="public-submit"
            >
              {sending ? labels.sending : localized(form.submit_label, locale) || labels.send}
              <svg
                width="21"
                height="21"
                viewBox="0 0 24 24"
                aria-hidden="true"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <path d="M3 12h17m-7-7 7 7-7 7" />
              </svg>
            </button>
          )}
        </div>
      )}
    </form>
  );
}
