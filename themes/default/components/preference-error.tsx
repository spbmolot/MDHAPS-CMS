'use client';

import { useSyncExternalStore } from 'react';
import { CircleAlert } from 'lucide-react';

import { accentStore } from '../../../packages/appearance/profile';

export function PreferenceError({ message, retry }: { message: string; retry: string }) {
  const { preferenceError } = useSyncExternalStore(
    accentStore.subscribe,
    accentStore.getSnapshot,
    accentStore.getServerSnapshot
  );
  if (!preferenceError) return null;
  return (
    <div className="border-t border-danger/20 bg-danger/5" role="alert">
      <div className="shell flex items-center justify-end gap-2 py-2 text-sm text-danger">
        <CircleAlert className="size-4 shrink-0" aria-hidden="true" />
        <span>{message}</span>
        <button
          type="button"
          onClick={accentStore.retry}
          className="shrink-0 px-2 py-2 font-medium underline underline-offset-4"
        >
          {retry}
        </button>
      </div>
    </div>
  );
}
