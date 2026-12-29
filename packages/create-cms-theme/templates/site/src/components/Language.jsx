'use client';

import { languages } from '../lib/labels';

export default function Language({ label, locale, paths }) {
  return (
    <label className="locale">
      <svg
        width="18"
        height="18"
        viewBox="0 0 20 20"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.35"
        aria-hidden="true"
      >
        <circle cx="10" cy="10" r="9" />
        <ellipse cx="10" cy="10" rx="4" ry="9" />
        <path d="M1 10h18" />
      </svg>
      <span aria-hidden="true">{locale.toUpperCase()}</span>
      <svg
        width="12"
        height="8"
        viewBox="0 0 12 8"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        aria-hidden="true"
      >
        <path d="M1 1l5 5 5-5" />
      </svg>
      <select
        data-testid="language"
        aria-label={label}
        value={locale}
        onChange={(event) => window.location.assign(paths[event.currentTarget.value])}
      >
        {Object.keys(paths).map((code) => (
          <option key={code} value={code} lang={code}>
            {languages[code] || code}
          </option>
        ))}
      </select>
    </label>
  );
}
