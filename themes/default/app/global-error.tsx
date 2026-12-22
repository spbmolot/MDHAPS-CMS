'use client';

import { useEffect } from 'react';

/**
 * Last-resort error boundary for failures in the root layout itself
 * (or anywhere when the segment boundary cannot render, e.g. during
 * on-demand ISR generation). Replaces the whole document, so it must
 * render its own <html> and <body> and stays dependency-free on purpose.
 */
export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <html lang="en">
      <body
        style={{
          fontFamily: 'system-ui, sans-serif',
          padding: '12vh 1.5rem',
          maxWidth: '32rem',
          margin: 'auto',
          color: 'rgb(var(--fg-rgb, 18 38 48))',
          backgroundColor: 'rgb(var(--bg-rgb, 253 252 250))',
          textAlign: 'center',
        }}
      >
        <h1 style={{ fontSize: '2rem', letterSpacing: '-.04em', marginBottom: '0.5rem' }}>
          Something went wrong
        </h1>
        <p style={{ color: 'rgb(var(--fg-muted-rgb, 79 100 109))', marginBottom: '1.5rem' }}>
          We couldn’t load the page. Please try again.
        </p>
        <button
          onClick={() => reset()}
          style={{
            padding: '0.875rem 1.5rem',
            cursor: 'pointer',
            background: 'rgb(var(--primary-rgb, 0 107 120))',
            color: 'rgb(var(--primary-fg-rgb, 255 255 255))',
            borderRadius: '2rem',
            border: '0',
            fontWeight: 600,
          }}
        >
          Try again
        </button>
      </body>
    </html>
  );
}
