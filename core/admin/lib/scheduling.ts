/**
 * Helpers for scheduling publication times.
 * `datetime-local` values are browser-local; the API stores ISO timestamps in UTC.
 */

export function isoToDateTimeLocal(value: string | null | undefined): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';

  // Shift the instant by the offset in effect at that instant, then format as
  // UTC. This yields the same wall-clock time in the user's local time zone.
  const localTime = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return localTime.toISOString().slice(0, 19);
}

export function dateTimeLocalToIso(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) return null;

  // A datetime-local string has no zone designator and is parsed as local time.
  const date = new Date(trimmed);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
}

export function isScheduleRangeValid(publishAt: string, unpublishAt: string): boolean {
  if (!publishAt || !unpublishAt) return true;
  const publishTime = new Date(publishAt).getTime();
  const unpublishTime = new Date(unpublishAt).getTime();
  if (Number.isNaN(publishTime) || Number.isNaN(unpublishTime)) return true;
  return unpublishTime > publishTime;
}

export function isScheduledForPublication(
  status: 'draft' | 'published',
  publishAt: string | null | undefined,
  now = new Date()
): boolean {
  if (status !== 'draft' || !publishAt) return false;
  const publishTime = new Date(publishAt).getTime();
  return !Number.isNaN(publishTime) && publishTime > now.getTime();
}

export function isFutureUnpublishTime(
  status: 'draft' | 'published',
  unpublishAt: string | null | undefined,
  now = new Date()
): boolean {
  if (status !== 'published' || !unpublishAt) return false;
  const unpublishTime = new Date(unpublishAt).getTime();
  return !Number.isNaN(unpublishTime) && unpublishTime > now.getTime();
}
