import { Search } from 'lucide-react';

interface SearchFormProps {
  /** Locale-aware target of the GET form, e.g. /search or /ru/search */
  action: string;
  placeholder: string;
  /** Accessible name of the input — exactly "Search" in English (e2e contract) */
  ariaLabel: string;
  className?: string;
}

/**
 * Header search — a plain GET form, no client JS needed: Enter submits to
 * /search?q=… in the current locale (the e2e contract: input with
 * aria-label="Search" in the en locale).
 */
export function SearchForm({ action, placeholder, ariaLabel, className = '' }: SearchFormProps) {
  return (
    <form action={action} method="get" role="search" className={className}>
      <div className="relative">
        <Search
          className="pointer-events-none absolute start-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
          aria-hidden="true"
        />
        <input
          type="search"
          name="q"
          placeholder={placeholder}
          aria-label={ariaLabel}
          className="h-10 w-full rounded-full border border-transparent bg-surface-muted pe-4 ps-10 text-base text-foreground placeholder:text-muted transition-colors focus:border-primary focus:bg-surface focus:outline-none focus:ring-2 focus:ring-ring md:text-sm"
        />
      </div>
    </form>
  );
}
