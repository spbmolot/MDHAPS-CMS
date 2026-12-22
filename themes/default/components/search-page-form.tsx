'use client';

import { useEffect, useRef } from 'react';
import { Search } from 'lucide-react';

interface SearchPageFormProps {
  /** The query from the URL — stays in the input after submit */
  initialQuery?: string;
  /** Locale-aware target of the GET form, e.g. /search or /ru/search */
  action: string;
  labels: {
    placeholder: string;
    inputAriaLabel: string;
    button: string;
  };
}

/**
 * The big search form of the /search page. A plain GET form (works without
 * JS); the client-side part only moves the focus into the input, including
 * after client-side navigation, where the autofocus attribute alone would
 * not fire.
 */
export function SearchPageForm({ initialQuery = '', action, labels }: SearchPageFormProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  return (
    <form
      action={action}
      method="get"
      role="search"
      className="mt-7 flex items-center gap-1 rounded-full border border-border-strong bg-surface p-1 shadow-card transition focus-within:border-primary focus-within:ring-2 focus-within:ring-ring"
    >
      <div className="relative min-w-0 flex-1">
        <Search
          className="pointer-events-none absolute start-3 top-1/2 size-5 -translate-y-1/2 text-muted"
          aria-hidden="true"
        />
        <input
          ref={inputRef}
          type="search"
          name="q"
          defaultValue={initialQuery}
          placeholder={labels.placeholder}
          aria-label={labels.inputAriaLabel}
          autoFocus
          className="h-12 w-full rounded-full bg-transparent ps-10 text-foreground placeholder:text-muted focus:outline-none"
        />
      </div>
      <button type="submit" className="button min-h-12 shrink-0 px-4 sm:px-7">
        {labels.button}
      </button>
    </form>
  );
}
