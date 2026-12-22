import { Skeleton } from '@/components/skeleton';

/**
 * Search page loading skeleton — title, the form row and result lines
 * in the same narrow column the results use.
 */
export default function Loading() {
  return (
    <div aria-hidden="true" className="py-12 sm:py-16">
      <div className="column">
        <Skeleton className="h-16 w-40" />
        <Skeleton className="mt-4 h-6 w-3/4" />
        <Skeleton className="mt-7 h-14 w-full rounded-full" />
        <div className="mt-10 space-y-6">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i}>
              <Skeleton className="h-6 w-3/5" />
              <Skeleton className="mt-2 h-4 w-full" />
              <Skeleton className="mt-1.5 h-4 w-4/5" />
              <Skeleton className="mt-2 h-3 w-20" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
