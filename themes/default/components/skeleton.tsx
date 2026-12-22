/**
 * Placeholder block for loading skeletons. Purely decorative — the pulse
 * animation is disabled for users who prefer reduced motion (globals.css).
 */
export function Skeleton({ className = '' }: { className?: string }) {
  return (
    <div aria-hidden="true" className={`animate-pulse rounded-lg bg-surface-muted ${className}`} />
  );
}
