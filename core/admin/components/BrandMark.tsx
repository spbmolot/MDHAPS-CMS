export function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 40 40"
      fill="none"
      aria-hidden="true"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        d="M2 8.2A3.2 3.2 0 0 1 6.8 5.4L19 12.3v23L3.7 27A3.2 3.2 0 0 1 2 24.2Z"
        fill="var(--brand)"
      />
      <path d="M2 8.2A3.2 3.2 0 0 1 6.8 5.4L19 12.3v11.4Z" fill="var(--brand-mid)" />
      <path
        d="M21 12.3 33.2 5.4A3.2 3.2 0 0 1 38 8.2v16a3.2 3.2 0 0 1-1.7 2.8L21 35.3Z"
        fill="var(--brand-mid)"
      />
      <path d="M21 12.3 33.2 5.4A3.2 3.2 0 0 1 38 8.2L21 23.7Z" fill="var(--brand-light)" />
    </svg>
  );
}
