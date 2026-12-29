'use client';

import { useRef, useState } from 'react';

async function send(path, body, headers) {
  const result = await fetch(path, {
    method: 'POST',
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    cache: 'no-store',
    redirect: 'error',
    signal: AbortSignal.timeout(20000),
    headers,
    body,
  });
  if (!result.ok) throw new Error(result.status === 409 ? 'expired' : 'error');
  return result.json();
}

export default function RequestForm({ form, locale, subject, copy }) {
  const [status, setStatus] = useState('');
  const token = useRef('');
  const sending = useRef(false);
  const text = (value) => value?.[locale] || value?.en;
  const busy = status === 'busy';
  const action = '/api/public/forms/' + encodeURIComponent(form.slug) + '/';

  async function submit(event) {
    event.preventDefault();
    if (sending.current) return;
    const fields = new FormData(event.currentTarget);
    const values = Object.fromEntries(
      form.fields.map(({ key }) => [key, String(fields.get(key) ?? '').trim()])
    );
    const source = { version: form.version, locale };
    sending.current = true;
    setStatus('busy');
    try {
      // Reuse the single-use token after an ambiguous network error to prevent duplicate leads.
      if (!token.current) {
        const challenge = await send(action + 'view', JSON.stringify(source), {
          'Content-Type': 'application/json',
        });
        if (!challenge.token) throw new Error('error');
        token.current = challenge.token;
      }
      const body = new FormData();
      body.append(
        'payload',
        JSON.stringify({
          ...source,
          token: token.current,
          values,
          consent: fields.has('consent'),
          website: fields.get('website') || '',
        })
      );
      const response = await send(action + 'submit', body);
      if (response.ok !== true) throw new Error('error');
      setStatus('sent');
    } catch (error) {
      sending.current = false;
      setStatus(error.message === 'expired' ? 'expired' : 'error');
    }
  }

  if (status === 'sent')
    return (
      <p role="status" data-testid="sent">
        {copy.sent}
      </p>
    );
  return (
    <form method="post" data-testid="request-form" aria-busy={busy} onSubmit={submit}>
      <h2>{text(form.title)}</h2>
      {text(form.description) && <p>{text(form.description)}</p>}
      <fieldset disabled={busy}>
        {form.fields.map(({ key, label, type, required }) => (
          <label key={key}>
            {text(label)}
            {required && ' *'}
            {type === 'textarea' ? (
              <textarea
                name={key}
                data-testid={key}
                required={required}
                maxLength={5000}
                rows={5}
              />
            ) : (
              <input
                name={key}
                type={type}
                data-testid={key}
                required={required}
                defaultValue={key === 'subject' ? subject : ''}
                maxLength={type === 'email' ? 254 : type === 'tel' ? 40 : 500}
              />
            )}
          </label>
        ))}
        <label hidden aria-hidden="true">
          Website <input name="website" autoComplete="off" tabIndex={-1} />
        </label>
        <label className="consent">
          <input name="consent" data-testid="consent" type="checkbox" required />
          {copy.consent}
        </label>
        {status && !busy && <p role="alert">{copy[status]}</p>}
        <button
          type="submit"
          data-testid="submit"
          className="button"
          disabled={status === 'expired'}
        >
          {text(form.submit_label)} <span aria-hidden="true">{busy ? '…' : '↗'}</span>
        </button>
      </fieldset>
    </form>
  );
}
